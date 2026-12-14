import logging

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request

from app.config import get_settings

logger = logging.getLogger(__name__)
SESSION_COOKIE = "__Secure-neon-auth.session_token"

router = APIRouter(prefix="/api")


def _session_user(cookie: str) -> dict:
    base = get_settings().neon_auth_base_url
    try:
        response = httpx.get(
            f"{base}/get-session",
            headers={"cookie": cookie},
            timeout=5.0,
        )
        body = response.json() if response.status_code == 200 else None
    except (httpx.HTTPError, ValueError):
        logger.warning("neon auth get-session failed")
        raise HTTPException(status_code=503, detail="could not check the session")
    user = body.get("user") if isinstance(body, dict) else None
    if not isinstance(user, dict) or not user.get("id") or not user.get("email"):
        raise HTTPException(status_code=401, detail="login required")
    return user


def require_user(request: Request) -> str:
    cookie = request.headers.get("cookie") or ""
    if SESSION_COOKIE not in cookie:
        raise HTTPException(status_code=401, detail="login required")
    user = _session_user(cookie)
    email = str(user["email"]).strip().lower()
    if email not in get_settings().allowed_emails:
        logger.info("neon session is not in ALLOWED_EMAILS")
        raise HTTPException(status_code=403, detail="not allowed")
    return email


@router.get("/me")
def me(user: str = Depends(require_user)):
    return {"user": user}