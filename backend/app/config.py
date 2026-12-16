import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _required(name):
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(
            f"Missing required environment variable {name} "
            "(copy backend/.env.example to backend/.env)"
        )
    return value


def _app_private_key():
    raw = _required("GITHUB_APP_PRIVATE_KEY")
    if "-----BEGIN" in raw:
        return raw.replace("\\n", "\n")
    path = Path(raw).expanduser()
    if not path.is_absolute():
        path = ROOT / "backend" / path
    return path.read_text(encoding="utf-8")


def _api_port() -> int:
    raw = os.environ.get("API_PORT", "").strip() or "8000"
    if not raw.isdigit() or not 1 <= int(raw) <= 65535:
        raise RuntimeError("API_PORT must be a port from 1 to 65535")
    return int(raw)


def _sheet_key():
    key_file = os.environ.get("GOOGLE_SERVICE_ACCOUNT_FILE", "").strip()
    if not key_file:
        return None
    path = Path(key_file).expanduser()
    return path if path.is_absolute() else ROOT / "backend" / path


@dataclass(frozen=True)
class Settings:
    database_url: str
    models_dir: Path
    webhook_secret: str
    github_app_id: str
    github_app_private_key: str
    neon_auth_base_url: str
    sheet_key_file: Path | None
    api_port: int


@lru_cache
def get_settings():
    database_url = _required("DATABASE_URL")
    if not database_url.startswith("postgresql+psycopg://"):
        raise RuntimeError(
            "DATABASE_URL must start with postgresql+psycopg:// "
            "(SQLAlchemy + psycopg 3)"
        )
    
    webhook_secret = _required("GITHUB_WEBHOOK_SECRET")
    github_app_id = _required("GITHUB_APP_ID")
    github_app_private_key = _app_private_key()
    neon_auth_base_url = _required("NEON_AUTH_BASE_URL").rstrip("/")

    if not neon_auth_base_url.startswith("https://"):
        raise RuntimeError(
            "NEON_AUTH_BASE_URL must be the https URL from the Neon console"
        )
    return Settings(
        database_url=database_url,
        models_dir=Path(os.environ.get("MODELS_DIR") or ROOT / "models"),
        webhook_secret=webhook_secret,
        github_app_id=github_app_id,
        github_app_private_key=github_app_private_key,
        neon_auth_base_url=neon_auth_base_url,
        sheet_key_file=_sheet_key(),
        api_port=_api_port(),
    )