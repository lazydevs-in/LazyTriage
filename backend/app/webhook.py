import hashlib
import hmac
import json
import logging

from fastapi import APIRouter, BackgroundTasks, Header, HTTPException, Request

from app.config import get_settings

logger = logging.getLogger(__name__)
router = APIRouter()


def valid_signature(secret: str, body: bytes, signature: str | None) -> bool:
    if not signature or not signature.startswith("sha256="):
        return False
    expected = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)


def handle_issue_event(repo: str, action: str, number: int) -> None:
    # shortcut: only logs; Step 7.2 triages and saves the issue here
    logger.info("issues event %s #%s action=%s", repo, number, action)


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

    issue = payload.get("issue") or {}
    background.add_task(handle_issue_event, repo, str(payload.get("action", "")), issue.get("number"))
    return {"status": "accepted"}