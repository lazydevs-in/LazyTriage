from contextlib import asynccontextmanager

from fastapi import FastAPI, Response
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.config import get_settings
from app.db import get_engine, init_db


MODEL_FILES = ("type_v1.joblib", "severity_v1.joblib", "duplicates_v1.json", "teams_v1.json")


@asynccontextmanager
async def lifespan(app: FastAPI):
    get_settings()  
    init_db(get_engine())  
    yield


app = FastAPI(title="LazyTriage", lifespan=lifespan)


def check_database():
    try:
        with get_engine().connect() as conn:
            conn.execute(text("SELECT 1"))
        return "ok"
    except SQLAlchemyError:
        return "unreachable"  


def missing_models():
    models_dir = get_settings().models_dir
    return [name for name in MODEL_FILES if not (models_dir / name).is_file()]


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/ready")
def ready(response: Response):
    database = check_database()
    missing = missing_models()
    ok = database == "ok" and not missing
    response.status_code = 200 if ok else 503
    return {"status": "ok" if ok else "not ready", "database": database, "missing_models": missing}