import hashlib
import hmac
import json

import pytest
from fastapi.testclient import TestClient

from app import main, webhook
from app.config import get_settings
import threading
import time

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

def fake_steps(monkeypatch, saved):
    calls = []
    monkeypatch.setattr(webhook, "issue_saved", lambda repo, number: saved)
    monkeypatch.setattr(webhook, "triage_new_issue", lambda m, repo, issue: calls.append("triage"))
    monkeypatch.setattr(webhook, "update_issue", lambda m, repo, action, issue, label: calls.append(action))
    return calls

@pytest.mark.parametrize("action,saved,expected", [
    ("opened", False, ["triage"]),
    ("labeled", True, ["labeled"]),
    ("labeled", False, ["triage", "labeled"]),
    ("closed", False, ["triage", "closed"]),
    ("assigned", False, []),
])
def test_event_routing(monkeypatch, action, saved, expected):
    calls = fake_steps(monkeypatch, saved)
    webhook.handle_issue_event("M", "o/r", action, {"number": 7}, None)
    assert calls == expected

def test_lifecycle_waits_for_running_triage(monkeypatch):
    saved = threading.Event()
    started = threading.Event()
    calls = []

    def slow_triage(models, repo, issue):
        started.set()
        time.sleep(0.2)
        calls.append("triage")
        saved.set()

    monkeypatch.setattr(webhook, "issue_saved", lambda repo, number: saved.is_set())
    monkeypatch.setattr(webhook, "triage_new_issue", slow_triage)
    monkeypatch.setattr(webhook, "update_issue", lambda m, repo, action, issue, label: calls.append(action))

    opened = threading.Thread(
        target=webhook.handle_issue_event, args=("M", "o/r", "opened", {"number": 7}, None)
    )
    opened.start()
    assert started.wait(timeout=2)
    webhook.handle_issue_event("M", "o/r", "labeled", {"number": 7}, "lazybot:question")
    opened.join(timeout=2)
    assert calls == ["triage", "labeled"]

def post_raw(client, event, body):
    sig = "sha256=" + hmac.new(SECRET.encode(), body, hashlib.sha256).hexdigest()
    headers = {"X-GitHub-Event": event, "X-Hub-Signature-256": sig, "Content-Type": "application/json"}
    return client.post("/webhook", content=body, headers=headers)

@pytest.mark.parametrize("event,body,expected", [
    ("push", b'{"ref": "main"}', (200, {"status": "ignored", "reason": "event"})),
    ("issues", b"{not json", (400, {"detail": "invalid json"})),
    ("issues", b'["a list"]', (400, {"detail": "invalid payload"})),
    ("issues", b'{"repository": {"full_name": "owner/allowed"}, "issue": {"number": "7"}}',
     (400, {"detail": "invalid issue"})),
])
def test_other_events_and_bad_payloads(client, monkeypatch, event, body, expected):
    calls = []
    monkeypatch.setattr(webhook, "handle_issue_event", lambda *args: calls.append(args))
    r = post_raw(client, event, body)
    assert (r.status_code, r.json()) == expected
    assert calls == []