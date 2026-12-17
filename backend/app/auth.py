import logging
import os
import httpx
from fastapi import APIRouter, Depends, HTTPException, Request

from app.config import get_settings

logger = logging.getLogger(__name__)
SESSION_COOKIE = "__Secure-neon-auth.session_token"


APP_ORIGIN = os.getenv(
    "APP_ORIGIN",
    "http://127.0.0.1:3000"
).rstrip("/")

router = APIRouter(prefix="/api")


def _auth_get(path: str, cookie: str) -> httpx.Response:
    base = get_settings().neon_auth_base_url
    try:
        return httpx.get(f"{base}{path}", headers={"cookie": cookie}, timeout=5.0)
    except httpx.HTTPError:
        logger.warning("neon auth %s failed", path)
        raise HTTPException(status_code=503, detail="could not check the session")


def _json_code(response: httpx.Response) -> str:
    try:
        body = response.json()
    except ValueError:
        return ""
    if isinstance(body, dict) and isinstance(body.get("code"), str):
        return body["code"]
    return ""


def _session_user(cookie: str) -> dict:
    response = _auth_get("/get-session", cookie)
    if response.status_code >= 500:
        raise HTTPException(status_code=503, detail="could not check the session")
    if response.status_code != 200:
        raise HTTPException(status_code=401, detail="login required")
    try:
        body = response.json()
    except ValueError:
        raise HTTPException(status_code=503, detail="could not check the session")
    user = body.get("user") if isinstance(body, dict) else None
    if not isinstance(user, dict) or not user.get("id") or not user.get("email"):
        raise HTTPException(status_code=401, detail="login required")
    return user


def _accounts(cookie: str) -> list:
    response = _auth_get("/list-accounts", cookie)
    if response.status_code == 401:
        raise HTTPException(status_code=401, detail="login required")
    if response.status_code != 200:
        logger.warning("neon auth list-accounts status %s code %s", response.status_code, _json_code(response))
        raise HTTPException(status_code=503, detail="could not check the session")
    try:
        body = response.json()
    except ValueError:
        raise HTTPException(status_code=503, detail="could not check the session")
    if not isinstance(body, list):
        raise HTTPException(status_code=503, detail="could not check the session")
    return body


def _provider_ids(accounts: list) -> list[str]:
    providers = []
    for account in accounts:
        if not isinstance(account, dict):
            providers.append("non-object")
            continue
        provider = account.get("providerId")
        providers.append(provider if isinstance(provider, str) and provider else "missing")
    return providers


def _github_account_id(accounts: list) -> str | None:
    for account in accounts:
        if not isinstance(account, dict) or account.get("providerId") != "github":
            continue
        account_id = account.get("id")
        if isinstance(account_id, str) and account_id:
            return account_id
    return None


def require_user(request: Request) -> str:
    cookie = request.headers.get("cookie") or ""
    if SESSION_COOKIE not in cookie:
        raise HTTPException(status_code=401, detail="login required")
    user = _session_user(cookie)
    accounts = _accounts(cookie)
    if _github_account_id(accounts) is None:
        logger.warning("neon session has no github account; providers=%s", _provider_ids(accounts))
        raise HTTPException(status_code=401, detail="github login required")
    return str(user["email"]).strip().lower()


def request_origin(request: Request) -> str:
    return _origin_header(request.headers.get("origin"))


def _origin_header(origin: str | None) -> str:
    value = (origin or "").strip()
    if value and value.lower() != "null":
        return value
    return APP_ORIGIN


def github_user_token(cookie: str, origin: str | None = None) -> str:
    account_id = _github_account_id(_accounts(cookie))
    if account_id is None:
        raise HTTPException(status_code=401, detail="github login required")
    base = get_settings().neon_auth_base_url
    sent = _origin_header(origin)
    try:
        response = httpx.post(
            f"{base}/get-access-token",
            headers={"cookie": cookie, "origin": sent},
            json={"accountId": account_id},
            timeout=5.0,
        )
    except httpx.HTTPError:
        logger.warning("neon auth get-access-token failed")
        raise HTTPException(status_code=503, detail="could not check the GitHub login")
    if response.status_code == 401:
        raise HTTPException(status_code=401, detail="login required")
    if response.status_code != 200:
        logger.warning(
            "neon auth get-access-token status %s code %s",
            response.status_code,
            _json_code(response),
        )
        raise HTTPException(status_code=502, detail="could not read the GitHub login")
    try:
        body = response.json()
    except ValueError:
        raise HTTPException(status_code=502, detail="could not read the GitHub login")
    token = body.get("accessToken") or body.get("token") if isinstance(body, dict) else None
    if not isinstance(token, str) or not token:
        raise HTTPException(status_code=502, detail="could not read the GitHub login")
    return token


@router.get("/me")
def me(user: str = Depends(require_user)):
    return {"user": user}
