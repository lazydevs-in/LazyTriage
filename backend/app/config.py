import os
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SHEET_ID = re.compile(r"^[A-Za-z0-9_-]{20,100}$")


def _required(name):
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"Missing required environment variable {name} (copy backend/.env.example to backend/.env)")
    return value


def _sheet_settings():
    key_file = os.environ.get("GOOGLE_SERVICE_ACCOUNT_FILE", "").strip()
    sheet_id = os.environ.get("GOOGLE_SHEET_ID", "").strip()
    if not (key_file and sheet_id):
        return None, None
    if not SHEET_ID.match(sheet_id):
        raise RuntimeError("GOOGLE_SHEET_ID must be the id between /d/ and /edit in the sheet URL")
    path = Path(key_file).expanduser()
    return (path if path.is_absolute() else ROOT / "backend" / path), sheet_id


@dataclass(frozen=True)
class Settings:
    database_url: str
    models_dir: Path
    webhook_secret: str
    allowed_repos: frozenset[str]
    github_token: str
    admin_username: str
    admin_password_hash: str
    session_secret: str
    cookie_secure: bool
    sheet_key_file: Path | None
    sheet_id: str | None


@lru_cache
def get_settings():
    database_url = _required("DATABASE_URL")
    if not database_url.startswith("postgresql+psycopg://"):
        raise RuntimeError("DATABASE_URL must start with postgresql+psycopg:// (SQLAlchemy + psycopg 3)")
    webhook_secret = _required("GITHUB_WEBHOOK_SECRET")
    github_token = _required("GITHUB_TOKEN")
    admin_username = _required("ADMIN_USERNAME")
    admin_password_hash = _required("ADMIN_PASSWORD_HASH")
    session_secret = _required("SESSION_SECRET")
    if len(session_secret) < 32:
        raise RuntimeError("SESSION_SECRET must be at least 32 characters")
    cookie_secure = os.environ.get("COOKIE_SECURE", "false").strip().lower() == "true"
    allowed_repos = frozenset(
        r.strip().lower() for r in os.environ.get("ALLOWED_REPOS", "").split(",") if r.strip()
    )
    sheet_key_file, sheet_id = _sheet_settings()
    return Settings(
        database_url=database_url,
        models_dir=Path(os.environ.get("MODELS_DIR") or ROOT / "models"),
        webhook_secret=webhook_secret,
        allowed_repos=allowed_repos,
        github_token=github_token,
        admin_username=admin_username,
        admin_password_hash=admin_password_hash,
        session_secret=session_secret,
        cookie_secure=cookie_secure,
        sheet_key_file=sheet_key_file,
        sheet_id=sheet_id,
    )