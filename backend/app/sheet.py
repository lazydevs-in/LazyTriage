import json
import logging
import re
from datetime import datetime, timezone

import gspread
from google.auth.exceptions import GoogleAuthError
from gspread.utils import ValueInputOption
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_engine
from app.models import RepoSettings
from app.pipeline import log_event

logger = logging.getLogger(__name__)
NAMED_PEOPLE = {"user"}
SHEET_ID = re.compile(r"^[A-Za-z0-9_-]{20,100}$")
SHEET_URL = re.compile(r"/spreadsheets/d/([A-Za-z0-9_-]+)")
ISSUE_HEADER = ["repo", "number", "title", "type"]


class SheetError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def cell(value):
    if value is None:
        return ""
    if isinstance(value, datetime):

        return value.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    return value


def check_sharing(permissions):
    # shortcut: refuses link, domain and group sharing but does not check which people; add an email allowlist if the team grows
    loose = sorted({p.get("type", "unknown") for p in permissions} - NAMED_PEOPLE)
    if loose:
        raise SheetError(409, f"sheet is shared with {', '.join(loose)}: share it only with named people")


def push(book, tables):
    check_sharing(book.list_permissions())
    counts = {}
    for title, (header, rows) in tables.items():
        values = [header, *([cell(v) for v in row] for row in rows)]
        try:
            ws = book.worksheet(title)
        except gspread.WorksheetNotFound:
            ws = book.add_worksheet(title, rows=len(values), cols=len(header))
        ws.resize(rows=len(values), cols=len(header))
        ws.update(values, "A1", value_input_option=ValueInputOption.raw)
        counts[title] = len(values) - 1
    return counts


def sheet_id_from_url(url: str) -> str:
    match = SHEET_URL.search(url.strip())
    if not match or not SHEET_ID.match(match.group(1)):
        raise ValueError("sheet url must be a Google Sheets link")
    return match.group(1)


def service_account_email(path) -> str | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    email = data.get("client_email") if isinstance(data, dict) else None
    return email if isinstance(email, str) else None


def _sheet_error(exc) -> SheetError:
    reason = " ".join(str(part) for part in (type(exc).__name__, getattr(exc, "code", "")) if part)
    logger.warning("google sheet sync failed: %s", reason)
    return SheetError(502, f"Google Sheet sync failed ({reason})")


def append_issue(key_file, sheet_id, row):
    try:
        book = gspread.service_account(filename=str(key_file)).open_by_key(sheet_id)
        check_sharing(book.list_permissions())
        try:
            ws = book.worksheet("Issues")
        except gspread.WorksheetNotFound:
            ws = book.add_worksheet("Issues", rows=1, cols=len(ISSUE_HEADER))
            ws.append_row(ISSUE_HEADER, value_input_option=ValueInputOption.raw)
        ws.append_row([cell(value) for value in row], value_input_option=ValueInputOption.raw)
    except SheetError:
        raise
    except (gspread.exceptions.GSpreadException, GoogleAuthError, OSError, ValueError) as exc:
        raise _sheet_error(exc) from None


def record_issue(repo, number, title, pred_type):
    settings = get_settings()
    if not settings.sheet_key_file:
        return
    try:
        with Session(get_engine()) as session, session.begin():
            row = session.get(RepoSettings, repo)
            if row is None or not row.sheet_url:
                return
            append_issue(settings.sheet_key_file, sheet_id_from_url(row.sheet_url), [repo, number, title, pred_type])
            row.sheet_error = None
    except Exception as exc:
        message = str(exc) if isinstance(exc, SheetError) else type(exc).__name__
        logger.warning("sheet append failed for %s#%s: %s", repo, number, message)
        try:
            with Session(get_engine()) as session, session.begin():
                row = session.get(RepoSettings, repo)
                if row is not None:
                    row.sheet_error = message
                log_event(session, repo, number, "sheet_error", {"error": message})
        except Exception:
            logger.warning("could not store sheet error for %s#%s", repo, number)


def sync(key_file, sheet_id, tables):
    try:
        book = gspread.service_account(filename=key_file).open_by_key(sheet_id)
        return push(book, tables)
    except (gspread.exceptions.GSpreadException, GoogleAuthError, OSError, ValueError) as exc:
        raise _sheet_error(exc) from None