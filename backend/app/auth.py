import hashlib
import hmac
import os
import time
from collections import defaultdict, deque

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from itsdangerous import BadSignature, URLSafeTimedSerializer
from pydantic import BaseModel, Field

from app.config import get_settings

SCRYPT = {"n": 2**14, "r": 8, "p": 1, "dklen": 32}
COOKIE = "lazytriage_session"
MAX_AGE = 8 * 3600
MAX_FAILS, WINDOW = 5, 15 * 60
_fails: dict[str, deque] = defaultdict(deque)

router = APIRouter(prefix="/api")


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, **SCRYPT)
    return f"scrypt:{salt.hex()}:{digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, salt_hex, digest_hex = stored.split(":")
        if scheme != "scrypt":
            return False
        digest = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt_hex), **SCRYPT)
    except ValueError:
        return False
    return hmac.compare_digest(digest.hex(), digest_hex)


def _serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(get_settings().session_secret, salt="lazytriage-session")


def _too_many_failures(ip: str, now: float) -> bool:
    attempts = _fails[ip]
    while attempts and now - attempts[0] > WINDOW:
        attempts.popleft()
    return len(attempts) >= MAX_FAILS


def require_user(request: Request) -> str:
    token = request.cookies.get(COOKIE)
    if not token:
        raise HTTPException(status_code=401, detail="login required")
    try:
        data = _serializer().loads(token, max_age=MAX_AGE)
    except BadSignature:
        raise HTTPException(status_code=401, detail="login required")
    if data.get("user") != get_settings().admin_username:
        raise HTTPException(status_code=401, detail="login required")
    return data["user"]


class LoginBody(BaseModel):
    username: str = Field(max_length=100)
    password: str = Field(max_length=200)


@router.post("/login")
def login(body: LoginBody, request: Request, response: Response):
    ip = request.client.host if request.client else "unknown"
    now = time.monotonic()
    if _too_many_failures(ip, now):
        raise HTTPException(status_code=429, detail="too many attempts, try again later")

    settings = get_settings()
    user_ok = hmac.compare_digest(body.username.encode(), settings.admin_username.encode())
    password_ok = verify_password(body.password, settings.admin_password_hash)
    if not (user_ok and password_ok):
        _fails[ip].append(now)
        raise HTTPException(status_code=401, detail="invalid username or password")

    _fails.pop(ip, None)
    response.set_cookie(
        COOKIE, _serializer().dumps({"user": settings.admin_username}),
        max_age=MAX_AGE, httponly=True, samesite="lax", secure=settings.cookie_secure, path="/",
    )
    return {"user": settings.admin_username}


@router.post("/logout")
def logout(response: Response):
    response.delete_cookie(COOKIE, path="/")
    return {"status": "logged out"}


@router.get("/me")
def me(user: str = Depends(require_user)):
    return {"user": user}