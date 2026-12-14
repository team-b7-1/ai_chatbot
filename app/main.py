from contextlib import asynccontextmanager

from fastapi import FastAPI

from app import models  # noqa: F401  모델을 불러와야 테이블이 만들어진다
from app.db import create_db_and_tables


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 서버가 켜질 때 한 번: 없는 테이블을 만든다
    create_db_and_tables()
    yield


app = FastAPI(title="AI 스무고개 API", lifespan=lifespan)


@app.get("/api/health")
def health():
    return {"status": "ok"}