from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import get_settings


@asynccontextmanager
async def lifespan(app: FastAPI):
    get_settings()
    yield


app = FastAPI(title="LazyTriage", lifespan=lifespan)


@app.get("/health")
def health():
    return {"status": "ok"}