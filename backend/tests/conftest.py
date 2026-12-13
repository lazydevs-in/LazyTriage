import os

import pytest
from sqlalchemy import create_engine
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.db import init_db

from app.auth import hash_password
from app.config import get_settings

URL = os.environ.get("TEST_DATABASE_URL", "postgresql+psycopg://lazytriage:lazytriage@localhost:5434/lazytriage")

TEST_PASSWORD = "correct-horse-battery"
TEST_PASSWORD_HASH = hash_password(TEST_PASSWORD)


@pytest.fixture(autouse=True)
def test_env(monkeypatch):
    monkeypatch.setenv("GITHUB_WEBHOOK_SECRET", "test-secret")
    monkeypatch.setenv("GITHUB_TOKEN", "test-token")
    monkeypatch.setenv("ADMIN_USERNAME", "admin")
    monkeypatch.setenv("ADMIN_PASSWORD_HASH", TEST_PASSWORD_HASH)
    monkeypatch.setenv("SESSION_SECRET", "s" * 32)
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