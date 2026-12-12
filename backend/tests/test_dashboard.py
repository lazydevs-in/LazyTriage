from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from app import main
from app.auth import require_user
from app.db import get_session
from app.models import Issue

REPO = "test/dashboard"


@pytest.fixture
def client(session):
    main.app.dependency_overrides[get_session] = lambda: session
    yield TestClient(main.app)
    main.app.dependency_overrides.clear()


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