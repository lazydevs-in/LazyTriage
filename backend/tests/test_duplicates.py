from datetime import datetime, timezone

from app.duplicates import find_duplicates
from app.models import EMBED_DIM, Issue

CFG = {"candidates": 50, "w": 0.5, "show_top": 3,
    "tfidf": {"min_df": 2, "max_features": 1000, "sublinear_tf": True}}
REPO = "test/dups"


def vec(i):
    v = [0.0] * EMBED_DIM
    v[i] = 1.0
    return v


def day(n):
    return datetime(2026, 1, n, tzinfo=timezone.utc)


def add(session, number, text, embedding, created):
    session.add(Issue(repo=REPO, number=number, title=text, text=text, embedding=embedding, created_at=created))


def search(session, number, text, embedding, created, threshold=0.7):
    session.flush()
    return find_duplicates(session, REPO, number, text, embedding, created, CFG, threshold)


def test_only_older_issues_never_itself(session):
    add(session, 1, "save button crashes", vec(0), day(1))
    add(session, 2, "save button crashes", vec(0), day(2))  # the new issue, already stored
    add(session, 3, "save button crashes", vec(0), day(3))  # filed later: can't be the original
    found = search(session, 2, "save button crashes", vec(0), day(2))
    assert [d.number for d in found] == [1]
    assert found[0].score > 0.99


def test_at_most_show_top(session):
    for n in range(1, 6):
        add(session, n, "save button crashes", vec(0), day(n))
    found = search(session, 10, "save button crashes", vec(0), day(20))
    assert len(found) == 3


def test_unrelated_issue_is_not_suggested(session):
    add(session, 1, "dark mode theme request", vec(1), day(1))
    assert search(session, 2, "save button crashes", vec(0), day(2)) == []