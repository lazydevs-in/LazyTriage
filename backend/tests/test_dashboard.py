from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from app import main
from app.auth import require_user
from app.db import get_session
from app.models import Issue
from types import SimpleNamespace
from sqlalchemy import select
from app.models import Feedback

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


def test_requires_login(client):
    assert client.get("/api/overview").status_code == 401
    assert client.get("/api/review").status_code == 401
    assert client.post(f"/api/issues/{REPO}/1/review", json={"type": "bug"}).status_code == 401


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
    
def feedback_rows(session, number):
    issue_id = session.scalar(select(Issue.id).where(Issue.repo == REPO, Issue.number == number))
    return session.scalars(select(Feedback).where(Feedback.issue_id == issue_id)).all()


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