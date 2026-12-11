from datetime import datetime, timezone

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.models import EMBED_DIM, Issue


def vec(i):
    v = [0.0] * EMBED_DIM
    v[i] = 1.0
    return v


def make(number, embedding):
    return Issue(repo="test/repo", number=number, title=f"t{number}", text=f"t{number}",
                embedding=embedding, created_at=datetime(2026, 1, number, tzinfo=timezone.utc))


def test_nearest_issue_by_cosine(session):
    session.add_all([make(1, vec(0)), make(2, vec(1))])
    session.flush()
    query = vec(0)
    query[1] = 0.1  
    nearest = session.scalars(
        select(Issue).where(Issue.repo == "test/repo").order_by(Issue.embedding.cosine_distance(query)).limit(1)
    ).one()
    assert nearest.number == 1


def test_same_issue_cannot_be_stored_twice(session):
    session.add_all([make(1, vec(0)), make(1, vec(1))])
    with pytest.raises(IntegrityError):
        session.flush()