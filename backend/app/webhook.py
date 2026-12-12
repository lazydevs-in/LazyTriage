import hashlib
import hmac
import json
import logging
from datetime import datetime

from fastapi import APIRouter, BackgroundTasks, Header, HTTPException, Request
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_engine
from app.actions import apply_actions, plan_actions
from app.pipeline import log_event, triage_issue

logger = logging.getLogger(__name__)
router = APIRouter()

def valid_signature(secret: str, body: bytes, signature: str | None) -> bool:
    if not signature or not signature.startswith("sha256="):
        return False
    expected = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)

def handle_issue_event(models, repo: str, action: str, issue: dict) -> None:
    if action != "opened":
        return  # shortcut: closed/reopened/edited/labeled are handled in Step 7.4
    number = issue["number"]
    try:
        with Session(get_engine()) as session, session.begin():
            result = triage_issue(
                session, models, repo, number,
                issue.get("title") or "", issue.get("body") or "",
                datetime.fromisoformat(issue["created_at"]),
            )
            if result is None:
                return
            labels, comment = plan_actions(result)
            logger.info("triaged %s#%s labels=%s comment=%s dry_run=%s",
                        repo, number, labels, comment is not None, result.dry_run)
            if result.dry_run:
                log_event(session, repo, number, "dry_run", {"labels": labels, "comment": comment})
                return
    except IntegrityError:
        logger.info("%s#%s was already saved by a parallel delivery", repo, number)
        return
    except Exception:
        logger.exception("triage failed for %s#%s", repo, number)
        return
    apply_actions(repo, number, labels, comment)

@router.post("/webhook")
async def webhook(
    request: Request,
    background: BackgroundTasks,
    x_github_event: str | None = Header(default=None),
    x_hub_signature_256: str | None = Header(default=None),
):
    settings = get_settings()
    body = await request.body()
    if not valid_signature(settings.webhook_secret, body, x_hub_signature_256):
        raise HTTPException(status_code=401, detail="invalid signature")

    if x_github_event == "ping":
        return {"status": "pong"}
    if x_github_event != "issues":
        return {"status": "ignored", "reason": "event"}

    try:
        payload = json.loads(body)
    except ValueError:
        raise HTTPException(status_code=400, detail="invalid json")
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="invalid payload")

    repo = str((payload.get("repository") or {}).get("full_name", "")).lower()
    if repo not in settings.allowed_repos:
        return {"status": "ignored", "reason": "repo not allowed"}

    issue = payload.get("issue")
    if not isinstance(issue, dict) or not isinstance(issue.get("number"), int):
        raise HTTPException(status_code=400, detail="invalid issue")

    background.add_task(handle_issue_event, request.app.state.models, repo, str(payload.get("action", "")), issue)
    return {"status": "accepted"}