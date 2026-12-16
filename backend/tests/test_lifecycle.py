from datetime import datetime, timezone

import numpy as np
from sqlalchemy import select

from app.lifecycle import apply_lifecycle
from app.models import EMBED_DIM, Event, Feedback, Issue

REPO = "test/lifecycle"
CLASSES = ["bug", "feature_request", "question"]

def add_issue(session, number=1, pred_type="bug", needs_review=True):
    row = Issue(
        repo=REPO, number=number, title="App crashes", text="app crashes",
        embedding=np.zeros(EMBED_DIM, dtype=np.float32) + 0.01,
        created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        pred_type=pred_type, type_conf=0.5, needs_review=needs_review,
    )
    session.add(row)
    session.flush()
    return row

def update(session, action, label=None, number=1, issue=None):
    return apply_lifecycle(session, REPO, number, action, issue or {}, label, CLASSES)

def test_close_and_reopen_update_state(session):
    row = add_issue(session)
    assert update(session, "closed") and row.state == "closed"
    assert update(session, "reopened") and row.state == "open"
    assert session.scalar(select(Event.kind).where(Event.repo == REPO).limit(1)) == "closed"

def test_maintainer_correction_becomes_feedback(session):
    row = add_issue(session)
    assert update(session, "labeled", "lazybot:feature-request")
    fb = session.scalar(select(Feedback).where(Feedback.issue_id == row.id))
    assert (fb.field, fb.predicted, fb.corrected, fb.source) == ("type", "bug", "feature_request", "label")
    assert row.needs_review is False

def test_label_matching_prediction_is_not_feedback(session):
    row = add_issue(session)
    assert update(session, "labeled", "lazybot:bug") is False
    assert session.scalar(select(Feedback).where(Feedback.issue_id == row.id)) is None

def test_other_labels_are_ignored(session):
    add_issue(session)
    assert update(session, "labeled", "lazybot:needs-triage") is False
    assert update(session, "labeled", "good first issue") is False

def test_untriaged_issue_is_ignored(session):
    assert update(session, "closed", number=999) is False


def test_delete_removes_the_issue(session):
    row = add_issue(session)
    session.add(Feedback(
        issue_id=row.id, field="type", predicted="bug", corrected="question", source="dashboard",
    ))
    session.flush()
    assert update(session, "deleted")
    session.flush()
    assert session.get(Issue, row.id) is None
    assert session.scalar(select(Feedback.id).where(Feedback.issue_id == row.id)) is None
    assert session.scalar(select(Event.kind).where(Event.repo == REPO, Event.kind == "deleted")) == "deleted"