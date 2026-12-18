import unittest

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app.db import get_session
from app.deps import get_current_user
from app.errors import register_error_handlers
from app.models import Category, Game, User, Word
from app.routers.games import router


class GameStartApiTests(unittest.TestCase):
    def setUp(self):
        """테스트마다 임시 DB와 게임 시작에 필요한 데이터를 준비한다."""
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        SQLModel.metadata.create_all(self.engine)

        with Session(self.engine) as session:
            user = User(
                email="test@example.com",
                password_hash="test-hash",
                nickname="테스트",
            )
            category = Category(
                code="animal",
                name="동물",
                description="동물을 맞혀보세요.",
            )
            session.add_all([user, category])
            session.flush()

            word = Word(
                category_id=category.id,
                word="기린",
                level="쉬움",
            )
            session.add(word)
            session.commit()
            self.user_id = user.id

        def get_test_session():
            """실제 DB 대신 테스트 DB의 세션을 제공한다."""
            with Session(self.engine) as session:
                yield session

        def get_test_user():
            """게임을 시작할 테스트 사용자를 제공한다."""
            return User(id=self.user_id)

        self.app = FastAPI()
        self.app.include_router(router)
        register_error_handlers(self.app)

        self.app.dependency_overrides[get_session] = get_test_session
        self.app.dependency_overrides[get_current_user] = get_test_user
        self.client = TestClient(self.app)

    def tearDown(self):
        """테스트에 사용한 연결을 정리한다."""
        self.client.close()
        self.engine.dispose()

    def test_start_game(self):
        """게임이 생성되고 정답을 숨기는지 확인한다."""
        response = self.client.post(
            "/api/games",
            json={"category": "animal"},
        )

        self.assertEqual(response.status_code, 201)

        data = response.json()
        self.assertEqual(data["status"], "in_progress")
        self.assertEqual(data["remaining_count"], 20)
        self.assertIsNone(data["answer"])

        with Session(self.engine) as session:
            game = session.exec(select(Game)).one()
            self.assertEqual(game.id, data["id"])
            self.assertEqual(game.user_id, self.user_id)

    def test_start_game_with_unknown_category(self):
        """없는 카테고리는 거절하고 게임을 저장하지 않는다."""
        response = self.client.post(
            "/api/games",
            json={"category": "robot"},
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "VALIDATION_ERROR")

        with Session(self.engine) as session:
            games = session.exec(select(Game)).all()
            self.assertEqual(len(games), 0)

    def test_start_game_with_missing_category_data(self):
        """유효한 카테고리가 DB에 없으면 공통 500 오류를 반환한다."""
        response = self.client.post("/api/games", json={"category": "food"})

        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.json(), {
            "code": "INTERNAL_ERROR",
            "message": "서버 데이터에 문제가 있습니다.",
            "request_id": None,
        })
        with Session(self.engine) as session:
            self.assertEqual(session.exec(select(Game)).all(), [])

    def test_start_game_without_active_words(self):
        """카테고리에 활성 단어가 없으면 공통 500 오류를 반환한다."""
        with Session(self.engine) as session:
            word = session.exec(select(Word)).one()
            word.is_active = False
            session.add(word)
            session.commit()

        response = self.client.post("/api/games", json={"category": "animal"})

        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.json(), {
            "code": "INTERNAL_ERROR",
            "message": "서버 데이터에 문제가 있습니다.",
            "request_id": None,
        })
        with Session(self.engine) as session:
            self.assertEqual(session.exec(select(Game)).all(), [])

    def test_start_game_without_login(self):
        """로그인하지 않은 요청은 게임을 시작할 수 없다."""
        self.app.dependency_overrides.pop(get_current_user)

        response = self.client.post(
            "/api/games",
            json={"category": "animal"},
        )

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["code"], "UNAUTHORIZED")

        with Session(self.engine) as session:
            games = session.exec(select(Game)).all()
            self.assertEqual(len(games), 0)
