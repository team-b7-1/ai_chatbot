from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import CORS_ALLOW_ORIGINS, check_required_settings
from app.request_id import REQUEST_ID_HEADER, register_request_id
from app.seed import run_seed
from app import models  # noqa: F401  모델을 불러와야 테이블이 만들어진다
from app.db import create_db_and_tables
from app.errors import register_error_handlers
from app.routers import admin, auth, categories, games, me

@asynccontextmanager
async def lifespan(app: FastAPI):
    check_required_settings()  # 필수 환경 변수가 없으면 여기서 멈춘다
    create_db_and_tables()     # 없는 테이블을 만든다
    run_seed()                 # 카테고리·단어·관리자를 넣는다 (이미 있으면 건너뜀)
    yield


app = FastAPI(title="AI 스무고개 API", lifespan=lifespan)
register_error_handlers(app)
register_request_id(app)  # 에러 처리 다음, CORS 앞 (순서 중요)
# 프론트(cm71.unbrdn.me)와 API(cm71-api.unbrdn.me)의 주소가 달라서 브라우저 요청을 허용한다.
# 로그인은 쿠키가 아니라 Authorization 헤더(Bearer 토큰)라 credentials는 켜지 않는다.
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ALLOW_ORIGINS,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "Idempotency-Key"],
    expose_headers=[REQUEST_ID_HEADER],  # 브라우저 코드가 X-Request-ID 헤더를 읽을 수 있게
    max_age=600,
)
app.include_router(auth.router)
app.include_router(games.router)
app.include_router(categories.router)
app.include_router(admin.router)
app.include_router(me.router)


@app.get("/api/health")
def health():
    return {"status": "ok"}
