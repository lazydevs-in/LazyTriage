import hashlib
import hmac
import json
import logging
import threading
from datetime import datetime

from fastapi import APIRouter, BackgroundTasks, Header, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.actions import apply_actions, plan_actions
from app.config import get_settings
from app.db import get_engine
from app.lifecycle import apply_lifecycle
from app.models import Issue
from app.pipeline import log_event, triage_issue

logger = logging.getLogger(__name__)
router = APIRouter()
LIFECYCLE = {"closed", "reopened", "edited", "labeled"}

_LOCKS = [threading.Lock() for _ in range(64)]

def valid_signature(secret: str, body: bytes, signature: str | None) -> bool:
    if not signature or not signature.startswith("sha256="):
        return False
    expected = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)

def _issue_lock(repo: str, number: int) -> threading.Lock:
    return _LOCKS[hash((repo, number)) % len(_LOCKS)]

def issue_saved(repo: str, number: int) -> bool: 
    with Session(get_engine()) as session:
        return session.scalar(
            select(Issue.id).where(Issue.repo == repo, Issue.number == number)
        ) is not None

def triage_new_issue(models, repo: str, issue: dict) -> None:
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

def update_issue(models, repo: str, action: str, issue: dict, label: str | None) -> None:
    number = issue["number"]
    try:
        with Session(get_engine()) as session, session.begin():
            changed = apply_lifecycle(session, repo, number, action, issue, label, models.type_clf.classes)
        logger.info("%s %s#%s changed=%s", action, repo, number, changed)
    except Exception:
        logger.exception("lifecycle update failed for %s#%s", repo, number)

def handle_issue_event(models, repo: str, action: str, issue: dict, label: str | None) -> None:
    if action != "opened" and action not in LIFECYCLE:
        return
    with _issue_lock(repo, issue["number"]):
        if action == "opened" or not issue_saved(repo, issue["number"]):
            triage_new_issue(models, repo, issue)
        if action in LIFECYCLE:
            update_issue(models, repo, action, issue, label)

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

    label = (payload.get("label") or {}).get("name")
    background.add_task(
        handle_issue_event, request.app.state.models, repo, str(payload.get("action", "")), issue, label
    )
    return {"status": "accepted"}