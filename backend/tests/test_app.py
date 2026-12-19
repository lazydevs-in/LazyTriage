import pytest
from fastapi.testclient import TestClient

from app.config import get_settings

DB = "postgresql+psycopg://lazytriage:lazytriage@127.0.0.1:5432/lazytriage"

@pytest.fixture(autouse=True)
def fresh_settings(monkeypatch):
    monkeypatch.setenv("GITHUB_WEBHOOK_SECRET", "test-secret")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()

def test_reads_env(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", DB)
    settings = get_settings()
    assert settings.database_url == DB
    assert settings.api_port == 8000
    assert settings.models_dir.name == "models"
    assert "github_app_slug" not in settings.__dataclass_fields__

def test_api_port_override(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", DB)
    monkeypatch.setenv("API_PORT", "8080")
    assert get_settings().api_port == 8080


def test_missing_database_url_fails(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        get_settings()

def test_wrong_driver_fails(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:p@localhost/db")
    with pytest.raises(RuntimeError, match=r"postgresql\+psycopg"):
        get_settings()

def test_plain_text_check_does_not_scan_plugin_entry_points(monkeypatch):
    import importlib.metadata

    from app import main  # installs the narwhals scan skip

    calls = []
    real = importlib.metadata.entry_points

    def wrapped(*args, **kwargs):
        calls.append(kwargs or args)
        return real(*args, **kwargs)

    monkeypatch.setattr(importlib.metadata, "entry_points", wrapped)
    from narwhals.dependencies import is_into_dataframe

    assert is_into_dataframe(["dark mode for the dashboard"]) is False
    assert calls == []


def test_health(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@localhost:5432/db")
    from app import main

    monkeypatch.setattr(main, "init_db", lambda engine: None)
    monkeypatch.setattr(main, "load_models", lambda models_dir: None)
    with TestClient(main.app) as client:
        assert client.get("/health").json() == {"status": "ok"}
        allowed = client.get("/health", headers={"origin": "http://localhost:3000"})
        assert allowed.headers["access-control-allow-origin"] == "http://localhost:3000"
        other = client.get("/health", headers={"origin": "http://evil.example"})
        assert other.headers.get("access-control-allow-origin") is None
        
@pytest.fixture
def ready_app(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@localhost:5432/db")
    monkeypatch.setenv("MODELS_DIR", str(tmp_path))
    from app import main

    monkeypatch.setattr(main, "init_db", lambda engine: None)
    monkeypatch.setattr(main, "load_models", lambda models_dir: None)
    return main, tmp_path

def test_ready_when_db_and_models_ok(ready_app, monkeypatch):
    main, models_dir = ready_app
    for name in main.MODEL_FILES:
        (models_dir / name).write_text("x")
    monkeypatch.setattr(main, "check_database", lambda: "ok")
    with TestClient(main.app) as client:
        r = client.get("/ready")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "database": "ok", "missing_models": []}

def test_not_ready_reports_what_is_wrong(ready_app, monkeypatch):
    main, models_dir = ready_app
    (models_dir / "type_v1.joblib").write_text("x")
    monkeypatch.setattr(main, "check_database", lambda: "unreachable")
    with TestClient(main.app) as client:
        r = client.get("/ready")
    body = r.json()
    assert r.status_code == 503
    assert body["database"] == "unreachable"
    assert set(body["missing_models"]) == set(main.MODEL_FILES) - {"type_v1.joblib"}