from datetime import datetime, timezone
from types import SimpleNamespace

import numpy as np
from sqlalchemy import func, select

from app import pipeline
from app.models import EMBED_DIM, Event, Issue, RepoSettings
from app.predict import Prediction, Triage

REPO = "test/pipeline"
MODELS = SimpleNamespace(duplicates={
    "candidates": 50, "w": 0.5, "show_top": 3,
    "tfidf": {"min_df": 2, "max_features": 1000, "sublinear_tf": True},
})

def vec(i):
    v = np.zeros(EMBED_DIM, dtype=np.float32)
    v[i] = 1.0
    return v

def fake_triage(confident=True, text="app crashes when clicking save"):
    return Triage(
        text=text,
        embedding=vec(0),
        type=Prediction("bug", 0.9 if confident else 0.4, confident),
        severity=Prediction("medium", 0.8, True),
        team=None,
        team_score=0.1,
        team_reason="no match",
    )

def run(session, monkeypatch, number, day, confident=True):
    monkeypatch.setattr(pipeline, "triage", lambda models, title, body, settings: fake_triage(confident))
    created = datetime(2026, 1, day, tzinfo=timezone.utc)
    return pipeline.triage_issue(session, MODELS, REPO, number, "App crashes", "", created)

def count_issues(session):
    return session.scalar(select(func.count()).select_from(Issue).where(Issue.repo == REPO))

def test_new_issue_is_saved_with_predictions(session, monkeypatch):
    result = run(session, monkeypatch, 1, 1)
    saved = session.scalar(select(Issue).where(Issue.repo == REPO, Issue.number == 1))
    assert saved.pred_type == "bug" and saved.needs_review is False
    assert session.get(RepoSettings, REPO).dry_run is True
    assert session.scalar(select(Event.kind).where(Event.repo == REPO)) == "triaged"
    assert result.duplicates == []

def test_redelivery_is_not_saved_twice(session, monkeypatch):
    run(session, monkeypatch, 1, 1)
    assert run(session, monkeypatch, 1, 1) is None
    assert count_issues(session) == 1

def test_unsure_type_goes_to_review(session, monkeypatch):
    result = run(session, monkeypatch, 1, 1, confident=False)
    assert result.issue.needs_review is True

def test_disabled_repo_is_skipped(session, monkeypatch):
    session.add(RepoSettings(repo=REPO, enabled=False))
    session.flush()
    assert run(session, monkeypatch, 1, 1) is None
    assert count_issues(session) == 0

def test_older_same_issue_is_found_as_duplicate(session, monkeypatch):
    run(session, monkeypatch, 1, 1)
    result = run(session, monkeypatch, 2, 2)
    assert [d.number for d in result.duplicates] == [1]