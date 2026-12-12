import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _required(name):
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"Missing required environment variable {name} (copy backend/.env.example to backend/.env)")
    return value


@dataclass(frozen=True)
class Settings:
    database_url: str
    models_dir: Path
    webhook_secret: str
    allowed_repos: frozenset[str]
    github_token: str



@lru_cache
def get_settings():
    database_url = _required("DATABASE_URL")
    if not database_url.startswith("postgresql+psycopg://"):
        raise RuntimeError("DATABASE_URL must start with postgresql+psycopg:// (SQLAlchemy + psycopg 3)")
    webhook_secret = _required("GITHUB_WEBHOOK_SECRET")
    github_token = _required("GITHUB_TOKEN")
    allowed_repos = frozenset(
        r.strip().lower() for r in os.environ.get("ALLOWED_REPOS", "").split(",") if r.strip()
    )
    return Settings(
        database_url=database_url,
        models_dir=Path(os.environ.get("MODELS_DIR") or ROOT / "models"),
        webhook_secret=webhook_secret,
        allowed_repos=allowed_repos,
        github_token=github_token,
    )