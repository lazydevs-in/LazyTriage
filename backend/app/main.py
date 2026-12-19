import os

# Skip pydantic's entry-point scan, which hangs on torch in this venv. This app loads no pydantic plugin.
# Torch's device-backend scan hangs on the same entry_points.txt reads. This app does not need torch's optional device backends at import.
os.environ.setdefault("PYDANTIC_DISABLE_PLUGINS", "1")
os.environ.setdefault("TORCH_DEVICE_BACKEND_AUTOLOAD", "0")


def skip_narwhals_plugin_scan():
    # sklearn asks narwhals whether classifier input is a dataframe. Narwhals answers by
    # reading every installed entry_points.txt. This app classifies plain strings, and that
    # scan can stall the webhook background task for minutes after HTTP 200.
    try:
        import narwhals.plugins as plugins
        from importlib.metadata import EntryPoints
    except ImportError:
        return

    def _no_plugins():
        return EntryPoints(())

    plugins._discover_entrypoints = _no_plugins


skip_narwhals_plugin_scan()

from contextlib import asynccontextmanager

from fastapi import FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.config import get_settings
from app.db import get_engine, init_db

from app.ml import load_models
from app.webhook import router as webhook_router
from app.auth import router as auth_router
from app.dashboard import router as dashboard_router

import logging

logging.basicConfig(level=logging.INFO, format="%(levelname)s:     %(name)s %(message)s")

MODEL_FILES = ("type_v1.joblib", "severity_v1.joblib", "duplicates_v1.json", "teams_v1.json")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    init_db(get_engine())
    app.state.models = load_models(settings.models_dir)
    yield


app = FastAPI(title="LazyTriage", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:3000", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)
app.include_router(webhook_router)
app.include_router(auth_router)
app.include_router(dashboard_router)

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