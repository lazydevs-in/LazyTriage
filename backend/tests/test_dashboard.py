from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app import main
from app.auth import require_user
from app.config import get_settings
from app.db import get_session
from app.models import Feedback, Issue

REPO = "test/dashboard"


@pytest.fixture
def client(session):
    main.app.dependency_overrides[get_session] = lambda: session
    yield TestClient(main.app)
    main.app.dependency_overrides.clear()


@pytest.fixture
def models(monkeypatch):
    fake = SimpleNamespace(type_clf=SimpleNamespace(classes=["bug", "feature_request", "question"]))
    monkeypatch.setattr(main.app.state, "models", fake, raising=False)


@pytest.fixture
def allowed(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://unused@localhost/unused")
    monkeypatch.setenv("ALLOWED_REPOS", REPO)
    get_settings.cache_clear()


def login():
    main.app.dependency_overrides[require_user] = lambda: "admin"


def make_issue(session, number, conf, needs_review, state="open", type_="bug"):
    session.add(Issue(
        repo=REPO, number=number, title=f"issue {number}", text="",
        state=state, created_at=datetime.now(timezone.utc),
        embedding=[0.0] * 384,
        pred_type=type_, type_conf=conf,
        pred_severity="medium", pred_team=None,
        needs_review=needs_review,
    ))
    session.flush()


def feedback_rows(session, number):
    issue_id = session.scalar(select(Issue.id).where(Issue.repo == REPO, Issue.number == number))
    return session.scalars(select(Feedback).where(Feedback.issue_id == issue_id)).all()


def test_requires_login(client):
    assert client.get("/api/overview").status_code == 401
    assert client.get("/api/review").status_code == 401
    assert client.post(f"/api/issues/{REPO}/1/review", json={"type": "bug"}).status_code == 401
    assert client.get("/api/repos").status_code == 401
    assert client.patch(f"/api/repos/{REPO}", json={"dry_run": False}).status_code == 401


def test_overview_counts(client, session):
    login()
    before = client.get("/api/overview").json()
    make_issue(session, 1, 0.95, False)
    make_issue(session, 2, 0.30, True, type_="question")
    make_issue(session, 3, 0.90, False, state="closed")
    after = client.get("/api/overview").json()

    assert after["issues"] - before["issues"] == 3
    assert after["open"] - before["open"] == 2
    assert after["needs_review"] - before["needs_review"] == 1
    assert after["by_type"]["bug"] - before["by_type"].get("bug", 0) == 2


def test_review_queue_least_confident_first(client, session):
    login()
    make_issue(session, 1, 0.50, True)
    make_issue(session, 2, 0.20, True)
    make_issue(session, 3, 0.40, True)
    make_issue(session, 4, 0.95, False)
    make_issue(session, 5, 0.10, True, state="closed")

    rows = client.get("/api/review?limit=100").json()
    mine = [r["number"] for r in rows if r["repo"] == REPO]

    assert mine == [2, 3, 1]
    assert rows[0]["url"].startswith("https://github.com/")


def test_review_limit_is_validated(client):
    login()
    assert client.get("/api/review?limit=0").status_code == 422
    assert client.get("/api/review?limit=101").status_code == 422
    assert client.get("/api/review?offset=-1").status_code == 422


def test_review_correction(client, session, models):
    login()
    make_issue(session, 1, 0.30, True, type_="bug")

    r = client.post(f"/api/issues/{REPO}/1/review", json={"type": "question"})

    assert r.status_code == 200
    assert r.json()["changed"] is True
    [fb] = feedback_rows(session, 1)
    assert (fb.predicted, fb.corrected, fb.source) == ("bug", "question", "dashboard")
    queue = client.get("/api/review?limit=100").json()
    assert all(row["repo"] != REPO for row in queue)


def test_review_confirm(client, session, models):
    login()
    make_issue(session, 2, 0.40, True, type_="bug")

    r = client.post(f"/api/issues/{REPO}/2/review", json={"type": "bug"})

    assert r.json()["changed"] is False
    [fb] = feedback_rows(session, 2)
    assert fb.predicted == fb.corrected == "bug"


def test_review_errors(client, session, models):
    login()
    make_issue(session, 3, 0.30, True)
    url = f"/api/issues/{REPO}/3/review"

    assert client.post(url, json={"type": "bgu"}).status_code == 422
    assert client.post(f"/api/issues/{REPO}/999/review", json={"type": "bug"}).status_code == 404
    assert client.post(url, json={"type": "bug"}).status_code == 200
    assert client.post(url, json={"type": "bug"}).status_code == 409
    assert len(feedback_rows(session, 3)) == 1


def test_list_repos_creates_defaults(client, allowed):
    login()
    [row] = client.get("/api/repos").json()
    assert row["repo"] == REPO
    assert row["enabled"] is True and row["dry_run"] is True


def test_patch_settings_changes_only_sent_fields(client, allowed):
    login()
    [before] = client.get("/api/repos").json()

    r = client.patch(f"/api/repos/{REPO}", json={
        "dry_run": False,
        "teams": {"backend": "API, database and auth"},
        "path_rules": [["backend/*", "backend"]],
    })

    assert r.status_code == 200
    [after] = client.get("/api/repos").json()
    assert after["dry_run"] is False
    assert after["teams"] == {"backend": "API, database and auth"}
    assert after["path_rules"] == [["backend/*", "backend"]]
    assert after["dup_threshold"] == before["dup_threshold"]


@pytest.mark.parametrize("body", [
    {},
    {"enabled": None},
    {"dup_threshold": 1.5},
    {"teams": {"@everyone": "ping all"}},
    {"path_rules": [["api/*", "ghost"]]},
    {"path_rules": [{"pattern": "api/*", "team": "backend"}]},
    {"repo": "evil/repo"},
])
def test_patch_rejects_bad_input(client, allowed, body):
    login()
    assert client.patch(f"/api/repos/{REPO}", json=body).status_code == 422


def test_patch_unknown_repo_is_404(client, allowed):
    login()
    assert client.patch("/api/repos/someone/else", json={"dry_run": False}).status_code == 404