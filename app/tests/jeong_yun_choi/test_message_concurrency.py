import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine, select

from app.db import get_session
from app.deps import get_current_user
from app.errors import register_error_handlers
from app.models import Category, Game, GameMessage, User, Word
from app.routers.games import router


class MessageConcurrencyTests(unittest.TestCase):
    def setUp(self):
        """동시 요청을 시험할 임시 DB와 게임을 준비한다."""
        self.temp_dir = tempfile.TemporaryDirectory()
        db_path = Path(self.temp_dir.name) / "concurrency.db"
        self.engine = create_engine(
            f"sqlite:///{db_path}",
            connect_args={"check_same_thread": False, "timeout": 5},
        )
        SQLModel.metadata.create_all(self.engine)

        with Session(self.engine) as session:
            user = User(email="concurrent@example.com", password_hash="test", nickname="테스트")
            category = Category(code="animal", name="동물", description="동물")
            session.add_all([user, category])
            session.flush()
            word = Word(category_id=category.id, word="기린", level="쉬움")
            session.add(word)
            session.flush()
            game = Game(
                user_id=user.id,
                category_id=category.id,
                word_id=word.id,
                used_count=19,
            )
            session.add(game)
            session.commit()
            self.user_id = user.id
            self.game_id = game.id

        def get_test_session():
            """요청마다 테스트 DB 세션을 제공한다."""
            with Session(self.engine) as session:
                yield session

        def get_test_user():
            """로그인한 테스트 사용자를 제공한다."""
            return User(id=self.user_id)

        self.app = FastAPI()
        self.app.include_router(router)
        register_error_handlers(self.app)
        self.app.dependency_overrides[get_session] = get_test_session
        self.app.dependency_overrides[get_current_user] = get_test_user

    def tearDown(self):
        """테스트 DB 연결과 임시 폴더를 정리한다."""
        self.engine.dispose()
        self.temp_dir.cleanup()

    def test_duplicate_request_does_not_log_save_failure(self):
        """같은 요청의 동시 처리는 저장 실패 대신 중복 처리로 기록한다."""
        with Session(self.engine) as session:
            game = session.get(Game, self.game_id)
            game.used_count = 0
            session.add(game)
            session.commit()

        barrier = threading.Barrier(2)

        def fake_ai(**kwargs):
            """두 질문의 AI 응답 시점을 맞춘다."""
            barrier.wait(timeout=10)
            return {"intent": "question", "reply": "YES", "is_correct": False}

        def send_question(_):
            """같은 요청 키로 질문을 보낸다."""
            with TestClient(self.app) as client:
                return client.post(
                    f"/api/games/{self.game_id}/messages",
                    json={"content": "다리가 있어?"},
                    headers={"Idempotency-Key": "same-key"},
                )

        with patch("app.llm.call_log.log_event") as log:
            with patch("app.services.messages.call_ai_for_message", side_effect=fake_ai):
                with ThreadPoolExecutor(max_workers=2) as executor:
                    responses = list(executor.map(send_question, range(2)))

        self.assertEqual([response.status_code for response in responses], [200, 200])
        events = [call.args[0] for call in log.call_args_list]
        self.assertIn("db_save_skipped", events)
        self.assertNotIn("db_save_fail", events)

        with Session(self.engine) as session:
            self.assertEqual(session.get(Game, self.game_id).used_count, 1)
            self.assertEqual(len(session.exec(select(GameMessage)).all()), 1)

    def test_concurrent_different_requests_do_not_exceed_limit(self):
        """19회 상태에서 동시 요청 두 개가 20회를 초과하지 않는다."""
        barrier = threading.Barrier(2)

        def fake_ai(**kwargs):
            """두 요청의 AI 처리가 비슷한 시점에 끝나도록 맞춘다."""
            barrier.wait(timeout=10)
            return {"intent": "question", "reply": "YES", "is_correct": False}

        def send(key):
            """서로 다른 요청 키로 질문을 보낸다."""
            with TestClient(self.app) as client:
                return client.post(
                    f"/api/games/{self.game_id}/messages",
                    json={"content": "다리가 있어?"},
                    headers={"Idempotency-Key": key},
                )

        with patch("app.services.messages.call_ai_for_message", side_effect=fake_ai):
            with ThreadPoolExecutor(max_workers=2) as executor:
                responses = list(executor.map(send, ["key-1", "key-2"]))

        self.assertEqual(sorted(response.status_code for response in responses), [200, 409])
        with Session(self.engine) as session:
            self.assertEqual(session.get(Game, self.game_id).used_count, 20)
            self.assertEqual(len(session.exec(select(GameMessage)).all()), 1)

    def test_concurrent_same_key_is_saved_once(self):
        """같은 키의 동시 요청은 문답과 횟수를 한 번만 저장한다."""
        barrier = threading.Barrier(2)

        def fake_ai(**kwargs):
            """두 요청의 AI 처리가 비슷한 시점에 끝나도록 맞춘다."""
            barrier.wait(timeout=10)
            return {"intent": "question", "reply": "YES", "is_correct": False}

        def send(_):
            """같은 요청 키로 같은 질문을 보낸다."""
            with TestClient(self.app) as client:
                return client.post(
                    f"/api/games/{self.game_id}/messages",
                    json={"content": "다리가 있어?"},
                    headers={"Idempotency-Key": "same-key"},
                )

        with patch("app.services.messages.call_ai_for_message", side_effect=fake_ai):
            with ThreadPoolExecutor(max_workers=2) as executor:
                responses = list(executor.map(send, range(2)))

        self.assertEqual([response.status_code for response in responses], [200, 200])
        self.assertEqual(responses[0].json()["message"], responses[1].json()["message"])
        with Session(self.engine) as session:
            self.assertEqual(session.get(Game, self.game_id).used_count, 20)
            self.assertEqual(len(session.exec(select(GameMessage)).all()), 1)
