import pytest
from fastapi.testclient import TestClient

from app.config import get_settings

DB = "postgresql+psycopg://lazytriage:lazytriage@127.0.0.1:5432/lazytriage"


@pytest.fixture(autouse=True)
def fresh_settings(monkeypatch):
    monkeypatch.delenv("MODELS_DIR", raising=False)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_reads_env(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", DB)
    settings = get_settings()
    assert settings.database_url == DB
    assert settings.models_dir.name == "models"


def test_missing_database_url_fails(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        get_settings()


def test_wrong_driver_fails(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:p@localhost/db")
    with pytest.raises(RuntimeError, match=r"postgresql\+psycopg"):
        get_settings()


def test_health(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@localhost:5432/db")
    from app import main

    monkeypatch.setattr(main, "init_db", lambda engine: None)
    with TestClient(main.app) as client:
        assert client.get("/health").json() == {"status": "ok"}