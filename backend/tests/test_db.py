import os
from datetime import datetime, timezone

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from app.db import init_db
from app.models import EMBED_DIM, Issue

URL = os.environ.get("TEST_DATABASE_URL", "postgresql+psycopg://lazytriage:lazytriage@localhost:5434/lazytriage")


@pytest.fixture
def session():
    engine = create_engine(URL)
    try:
        init_db(engine)
    except OperationalError:
        pytest.skip("Postgres not reachable: run docker compose up -d")
    with engine.connect() as conn:
        outer = conn.begin()
        with Session(bind=conn, join_transaction_mode="create_savepoint") as s:
            yield s
        outer.rollback()  
    engine.dispose()


def vec(i):
    v = [0.0] * EMBED_DIM
    v[i] = 1.0
    return v


def make(number, embedding):
    return Issue(repo="test/repo", number=number, title=f"t{number}", text=f"t{number}", embedding=embedding, created_at=datetime(2026, 1, number, tzinfo=timezone.utc))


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