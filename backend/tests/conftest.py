import os

os.environ.setdefault("PYDANTIC_DISABLE_PLUGINS", "1")
os.environ.setdefault("TORCH_DEVICE_BACKEND_AUTOLOAD", "0")

import pytest
from sqlalchemy import create_engine
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.db import init_db
from app.config import get_settings

URL = os.environ.get("TEST_DATABASE_URL", "postgresql+psycopg://lazytriage:lazytriage@localhost:5434/lazytriage")


@pytest.fixture(autouse=True)
def test_env(monkeypatch):
    monkeypatch.setenv("GITHUB_WEBHOOK_SECRET", "test-secret")
    monkeypatch.setenv("GITHUB_APP_ID", "12345")
    monkeypatch.setenv("GITHUB_APP_PRIVATE_KEY", "-----BEGIN PRIVATE KEY-----\nunused\n-----END PRIVATE KEY-----")
    monkeypatch.setenv("NEON_AUTH_BASE_URL", "https://auth.example.test/neondb/auth")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()

@pytest.fixture
def session():
    engine = create_engine(URL)
    try:
        init_db(engine)
    except OperationalError:
        if os.environ.get("REQUIRE_DB"):
            raise
        pytest.skip("Postgres not reachable: run docker compose up -d")
    with engine.connect() as conn:
        outer = conn.begin()
        with Session(bind=conn, join_transaction_mode="create_savepoint") as s:
            yield s
        outer.rollback()
    engine.dispose()