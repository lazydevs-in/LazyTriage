import os

import pytest
from sqlalchemy import create_engine
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.db import init_db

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