import unittest

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from app.db import get_session
from app.deps import get_current_user
from app.errors import register_error_handlers
from app.models import User
from app.routers.games import router


class MessageApiTests(unittest.TestCase):
    def test_missing_game_returns_404(self):
        """없는 게임에 질문하면 공통 404 오류를 반환한다."""
        # 실제 DB와 분리된 빈 테스트 DB를 준비한다.
        engine = create_engine(
            "sqlite://",
            connect_args = {"check_same_thread": False},
            poolclass = StaticPool,
        )
        SQLModel.metadata.create_all(engine)

        def get_test_session():
            """테스트 DB의 세션을 제공한다."""
            with Session(engine) as session:
                yield session

        def get_test_user():
            """로그인한 사용자가 있다고 가정한다."""
            return User(id=1)

        # 테스트용 앱에 게임 라우터와 공통 오류 처리를 연결한다.
        app = FastAPI()
        app.include_router(router)
        register_error_handlers(app)
        app.dependency_overrides[get_session] = get_test_session
        app.dependency_overrides[get_current_user] = get_test_user

        with TestClient(app) as client:
            response = client.post(
                "/api/games/1/messages",
                json = {"content": "동물이야?"},
            )

        # 없는 게임에 대한 프로젝트 공통 오류인지 확인한다.
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json().get("code"), "NOT_FOUND")
        engine.dispose()

    def test_unauthenticated_request_returns_401(self):
        """로그인하지 않은 질문 요청을 401로 거절한다."""
        app = FastAPI()
        app.include_router(router)
        register_error_handlers(app)

        def get_test_session():
            """실제 DB 대신 테스트용 세션을 제공한다."""
            engine = create_engine("sqlite://")
            with Session(engine) as session:
                yield session
            engine.dispose()

        app.dependency_overrides[get_session] = get_test_session

        with TestClient(app) as client:
            response = client.post(
                "/api/games/1/messages",
                json={"content": "동물이야?"},
            )

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["code"], "UNAUTHORIZED")
