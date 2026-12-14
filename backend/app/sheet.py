import logging
from datetime import datetime, timezone

import gspread
from google.auth.exceptions import GoogleAuthError
from gspread.utils import ValueInputOption

logger = logging.getLogger(__name__)
NAMED_PEOPLE = {"user"}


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


def sync(key_file, sheet_id, tables):
    try:
        book = gspread.service_account(filename=key_file).open_by_key(sheet_id)
        return push(book, tables)
    except (gspread.exceptions.GSpreadException, GoogleAuthError, OSError, ValueError) as e:
        reason = " ".join(str(part) for part in (type(e).__name__, getattr(e, "code", "")) if part)
        logger.warning("google sheet sync failed: %s", reason)
        raise SheetError(502, f"Google Sheet sync failed ({reason})") from None