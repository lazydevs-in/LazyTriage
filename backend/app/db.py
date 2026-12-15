from functools import lru_cache

from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase

from app.config import get_settings
from sqlalchemy.orm import Session



class Base(DeclarativeBase):
    pass


@lru_cache
def get_engine():
    return create_engine(get_settings().database_url, pool_pre_ping=True, connect_args={"connect_timeout": 5})


def init_db(engine):
    from app import models

    with engine.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    Base.metadata.create_all(engine)
    with engine.begin() as conn:
        conn.execute(text("ALTER TABLE repo_settings ADD COLUMN IF NOT EXISTS sheet_url TEXT"))
        conn.execute(text("ALTER TABLE repo_settings ADD COLUMN IF NOT EXISTS sheet_error TEXT"))
    

def get_session():
    with Session(get_engine()) as session:
        yield session