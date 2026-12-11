from contextlib import asynccontextmanager
from fastapi import FastAPI
from app.config import get_settings
from app.db import get_engine, init_db



@asynccontextmanager
async def lifespan(app: FastAPI):
    get_settings()
    init_db(get_engine()) 
    yield


app = FastAPI(title="LazyTriage", lifespan=lifespan)


@app.get("/health")
def health():
    return {"status": "ok"}