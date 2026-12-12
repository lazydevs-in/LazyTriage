import hashlib
import hmac
import json

import pytest
from fastapi.testclient import TestClient

from app import main, webhook
from app.config import get_settings

SECRET = "test-secret"

@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@localhost:5434/x")
    monkeypatch.setenv("GITHUB_WEBHOOK_SECRET", SECRET)
    monkeypatch.setenv("GITHUB_TOKEN", "test-token")
    monkeypatch.setenv("ALLOWED_REPOS", "Owner/Allowed")
    monkeypatch.setattr(main.app.state, "models", "M", raising=False)
    get_settings.cache_clear()
    yield TestClient(main.app)  # no "with": lifespan (DB, models) does not run
    get_settings.cache_clear()

def post(client, event, payload, secret=SECRET):
    body = json.dumps(payload).encode()
    sig = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    headers = {"X-GitHub-Event": event, "X-Hub-Signature-256": sig, "Content-Type": "application/json"}
    return client.post("/webhook", content=body, headers=headers)

def issue_event(repo):
    return {"action": "opened", "repository": {"full_name": repo}, "issue": {"number": 7}}

def test_ping_with_valid_signature(client):
    r = post(client, "ping", {"zen": "hi"})
    assert r.status_code == 200 and r.json() == {"status": "pong"}

def test_wrong_secret_is_rejected(client):
    assert post(client, "ping", {"zen": "hi"}, secret="wrong").status_code == 401

def test_missing_signature_is_rejected(client):
    r = client.post("/webhook", content=b"{}", headers={"X-GitHub-Event": "ping"})
    assert r.status_code == 401

def test_allowed_repo_runs_background_task(client, monkeypatch):
    calls = []
    monkeypatch.setattr(webhook, "handle_issue_event", lambda *args: calls.append(args))
    r = post(client, "issues", issue_event("owner/allowed"))
    assert r.json() == {"status": "accepted"}
    assert calls == [("M", "owner/allowed", "opened", {"number": 7}, None)]

def test_other_repo_is_ignored(client, monkeypatch):
    calls = []
    monkeypatch.setattr(webhook, "handle_issue_event", lambda *args: calls.append(args))
    r = post(client, "issues", issue_event("someone/else"))
    assert r.json() == {"status": "ignored", "reason": "repo not allowed"}
    assert calls == []