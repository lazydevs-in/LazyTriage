from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app import dashboard, main
from app.auth import require_user
from app.config import get_settings
from app.db import get_session
from app.models import Feedback, Issue
from app.pipeline import log_event
from app.sheet import SheetError
from io import BytesIO
from openpyxl import load_workbook

REPO = "test/dashboard"


@pytest.fixture
def client(session):
    main.app.dependency_overrides[get_session] = lambda: session
    yield TestClient(main.app)
    main.app.dependency_overrides.clear()


@pytest.fixture
def models(monkeypatch):
    fake = SimpleNamespace(
        type_clf=SimpleNamespace(version="v1", threshold=0.62, classes=["bug", "feature_request", "question"]),
        severity_clf=SimpleNamespace(version="v1", threshold=0.74, classes=["high", "low", "medium"]),
    )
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
    assert client.get("/api/models").status_code == 401
    assert client.get("/api/activity").status_code == 401
    assert client.get("/api/report.xlsx").status_code == 401
    assert client.post("/api/sheet-sync").status_code == 401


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
    

def add_feedback(session, number, predicted, corrected):
    issue_id = session.scalar(select(Issue.id).where(Issue.repo == REPO, Issue.number == number))
    session.add(Feedback(issue_id=issue_id, field="type", predicted=predicted,
                        corrected=corrected, source="label"))
    session.flush()


def test_overview_uses_corrected_type(client, session):
    login()
    before = client.get("/api/overview").json()["by_type"]
    make_issue(session, 1, 0.95, False, type_="bug")
    add_feedback(session, 1, "bug", "question")
    after = client.get("/api/overview").json()["by_type"]

    assert after.get("question", 0) - before.get("question", 0) == 1
    assert after.get("bug", 0) - before.get("bug", 0) == 0


def test_models_info(client, session, models):
    login()
    before = client.get("/api/models").json()["type_feedback"]
    make_issue(session, 1, 0.30, False)
    make_issue(session, 2, 0.30, False)
    add_feedback(session, 1, "bug", "bug")
    add_feedback(session, 2, "bug", "question")

    body = client.get("/api/models").json()

    assert [m["task"] for m in body["loaded"]] == ["type", "severity"]
    assert body["loaded"][0]["threshold"] == 0.62
    assert body["type_feedback"]["reviewed"] - before["reviewed"] == 2
    assert body["type_feedback"]["agreed"] - before["agreed"] == 1


def test_activity_newest_first_with_cursor(client, session):
    login()
    for n in (1, 2, 3):
        log_event(session, REPO, n, "test_kind", {"n": n})
    session.flush()

    page1 = client.get("/api/activity?kind=test_kind&limit=2").json()
    assert [e["issue_number"] for e in page1["events"]] == [3, 2]
    assert page1["next_before_id"] == page1["events"][-1]["id"]

    page2 = client.get(f"/api/activity?kind=test_kind&limit=2&before_id={page1['next_before_id']}").json()
    assert [e["issue_number"] for e in page2["events"]] == [1]
    assert page2["next_before_id"] is None


def test_activity_validation(client):
    login()
    assert client.get("/api/activity?limit=0").status_code == 422
    assert client.get("/api/activity?limit=201").status_code == 422
    assert client.get("/api/activity?kind=DROP TABLE").status_code == 422
    assert client.get("/api/activity?before_id=0").status_code == 422
    
def test_report_download(client, session, models):
    login()
    make_issue(session, 1, 0.30, True)

    r = client.get("/api/report.xlsx")

    assert r.status_code == 200
    assert r.headers["content-type"].startswith("application/vnd.openxmlformats")
    assert "attachment" in r.headers["content-disposition"]
    assert r.headers["cache-control"] == "no-store"
    wb = load_workbook(BytesIO(r.content))
    repos = [row[0] for row in wb["Issues"].iter_rows(min_row=2, values_only=True)]
    assert "test/dashboard" in repos


@pytest.fixture
def sheet_env(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://unused@localhost/unused")
    monkeypatch.setenv("GOOGLE_SERVICE_ACCOUNT_FILE", str(tmp_path / "key.json"))
    monkeypatch.setenv("GOOGLE_SHEET_ID", "a" * 44)
    get_settings.cache_clear()


def test_sheet_sync_not_configured(client, monkeypatch):
    login()
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://unused@localhost/unused")
    monkeypatch.delenv("GOOGLE_SERVICE_ACCOUNT_FILE", raising=False)
    monkeypatch.delenv("GOOGLE_SHEET_ID", raising=False)
    get_settings.cache_clear()

    r = client.post("/api/sheet-sync")

    assert r.status_code == 503
    assert client.get("/api/sheet-sync").status_code == 405


def test_sheet_sync_pushes_report(client, session, models, sheet_env, monkeypatch):
    login()
    make_issue(session, 1, 0.30, True)
    sent = {}

    def fake_sync(key_file, sheet_id, tables):
        sent.update(tables)
        return {title: len(rows) for title, (_, rows) in tables.items()}

    monkeypatch.setattr(dashboard.sheet, "sync", fake_sync)
    r = client.post("/api/sheet-sync")

    assert r.status_code == 200
    assert list(sent) == ["Summary", "Issues", "Feedback"]
    assert REPO in [row[0] for row in sent["Issues"][1]]
    assert r.json()["sheet_url"].endswith("a" * 44)


def test_sheet_sync_error_is_passed_on(client, session, models, sheet_env, monkeypatch):
    login()

    def failing_sync(key_file, sheet_id, tables):
        raise SheetError(502, "Google Sheet sync failed (APIError 403)")

    monkeypatch.setattr(dashboard.sheet, "sync", failing_sync)
    r = client.post("/api/sheet-sync")

    assert r.status_code == 502
    assert r.json() == {"detail": "Google Sheet sync failed (APIError 403)"}