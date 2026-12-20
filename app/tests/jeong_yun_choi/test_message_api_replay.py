import tempfile
import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, SQLModel, create_engine, select

from app.db import get_session
from app.deps import get_current_user
from app.errors import AppError, register_error_handlers
from app.llm.clients.mock_client import MockClient
from app.models import Category, Game, GameMessage, User, Word
from app.routers.games import router


class MessageReplayApiTests(unittest.TestCase):
    def setUp(self):
        """테스트 DB와 이미 처리된 문답을 준비한다."""
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        SQLModel.metadata.create_all(self.engine)
        with Session(self.engine) as session:
            user = User(email="replay@example.com", password_hash="test-hash", nickname="테스트")
            category = Category(code="animal", name="동물", description="동물 실습")
            session.add_all([user, category])
            session.flush()
            word = Word(category_id=category.id, word="기린", level="쉬움")
            session.add(word)
            session.flush()
            game = Game(user_id=user.id, category_id=category.id, word_id=word.id, used_count=1)
            session.add(game)
            session.flush()
            message = GameMessage(
                game_id=game.id, seq=1, content="목이 길어?", kind="question", reply="YES",
                idempotency_key="replay-key", request_id="practice-1",
            )
            session.add(message)
            session.commit()
            self.user_id = user.id
            self.game_id = game.id

        def get_test_session():
            """테스트 DB의 세션을 제공한다."""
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
        self.client = TestClient(self.app)

    def tearDown(self):
        """테스트에 사용한 연결을 정리한다."""
        self.client.close()
        self.engine.dispose()

    @patch("app.llm.call_log.log_event")
    @patch("app.services.messages.call_ai_for_message")
    def test_request_and_save_logs(self, ai, log):
        """질문 접수와 저장 성공을 같은 요청 번호로 기록한다."""
        ai.return_value = {"intent": "question", "reply": "YES", "is_correct": False}
        response = self.client.post(
            f"/api/games/{self.game_id}/messages",
            json={"content": "발이 있어?"},
            headers={"Idempotency-Key": "log-success"},
        )
        self.assertEqual(response.status_code, 200)
        events = {call.args[0]: call.kwargs for call in log.call_args_list}
        self.assertIn("request_received", events)
        self.assertIn("db_save_success", events)
        self.assertEqual(events["request_received"]["request_id"],
                         events["db_save_success"]["request_id"])

    @patch("app.llm.call_log.log_event")
    @patch("app.services.messages.call_ai_for_message")
    def test_save_failure_log(self, ai, log):
        """DB 저장에 실패하면 실패 로그를 기록한다."""
        ai.return_value = {"intent": "question", "reply": "YES", "is_correct": False}
        with patch("sqlmodel.Session.add_all", side_effect=IntegrityError("저장 실패", {}, Exception())):
            response = self.client.post(
                f"/api/games/{self.game_id}/messages", json={"content": "발이 있어?"}
            )
        self.assertEqual(response.status_code, 500)
        self.assertIn("db_save_fail", [call.args[0] for call in log.call_args_list])

    def test_replay_returns_saved_message_without_charging(self):
        """같은 요청은 기존 문답을 반환하고 횟수를 다시 차감하지 않는다."""
        response = self.client.post(
            f"/api/games/{self.game_id}/messages",
            json={"content": "목이 길어?"},
            headers={"Idempotency-Key": "replay-key"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["message"]["content"], "목이 길어?")
        self.assertIsNone(response.json()["game"]["answer"])
        with Session(self.engine) as session:
            self.assertEqual(session.get(Game, self.game_id).used_count, 1)
            self.assertEqual(len(session.exec(select(GameMessage)).all()), 1)

    def test_replay_after_game_ends_returns_answer(self):
        """종료된 게임의 재요청은 기존 문답과 현재 정답을 반환한다."""
        with Session(self.engine) as session:
            game = session.get(Game, self.game_id)
            game.status = "success"
            session.add(game)
            session.commit()
        response = self.client.post(
            f"/api/games/{self.game_id}/messages",
            json={"content": "목이 길어?"},
            headers={"Idempotency-Key": "replay-key"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["game"]["answer"], "기린")
        self.assertEqual(response.json()["game"]["used_count"], 1)

    @patch("app.services.messages.answer_turn")
    def test_previous_messages_are_sent_to_ai(self, answer_turn):
        """같은 게임의 이전 문답을 AI 함수에 전달한다."""
        answer_turn.return_value = {
            "intent": "question", "reply": "YES", "is_correct": False,
        }

        response = self.client.post(
            f"/api/games/{self.game_id}/messages",
            json={"content": "다리가 네 개야?"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            answer_turn.call_args.kwargs["history"],
            [{"question": "목이 길어?", "answer": "YES"}],
        )
        self.assertEqual(answer_turn.call_args.kwargs["user_input"], "다리가 네 개야?")

    @patch("app.services.messages.answer_turn")
    def test_first_question_sends_empty_history(self, answer_turn):
        """첫 질문은 빈 이전 문답 목록을 AI에 전달한다."""
        answer_turn.return_value = {
            "intent": "question", "reply": "YES", "is_correct": False,
        }
        with Session(self.engine) as session:
            message = session.exec(select(GameMessage)).one()
            session.delete(message)
            game = session.get(Game, self.game_id)
            game.used_count = 0
            session.add(game)
            session.commit()

        response = self.client.post(
            f"/api/games/{self.game_id}/messages",
            json={"content": "다리가 네 개야?"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(answer_turn.call_args.kwargs["history"], [])

    @patch("app.services.messages.call_ai_for_message")
    def test_new_question_is_saved(self, call_ai):
        """새 질문의 문답과 사용 횟수를 함께 저장한다."""
        call_ai.return_value = {"intent": "question", "reply": "YES", "is_correct": False}
        response = self.client.post(
            f"/api/games/{self.game_id}/messages",
            json={"content": "다리가 네 개야?"},
            headers={"Idempotency-Key": "new-key"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["message"]["seq"], 2)
        self.assertEqual(response.json()["game"]["used_count"], 2)
        self.assertIsNone(response.json()["game"]["answer"])
        with Session(self.engine) as session:
            self.assertEqual(len(session.exec(select(GameMessage)).all()), 2)

    @patch("app.services.messages.call_ai_for_message")
    def test_correct_answer_on_last_turn_succeeds(self, call_ai):
        """20번째 입력에서 정답이면 실패보다 성공을 우선한다."""
        with Session(self.engine) as session:
            game = session.get(Game, self.game_id)
            game.used_count = 19
            session.add(game)
            session.commit()
        call_ai.return_value = {"intent": "guess", "reply": "YES", "is_correct": True}
        response = self.client.post(
            f"/api/games/{self.game_id}/messages",
            json={"content": "기린이야?"},
            headers={"Idempotency-Key": "last-win"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["message"]["reply"], "CORRECT")
        self.assertEqual(response.json()["game"]["status"], "success")
        self.assertEqual(response.json()["game"]["used_count"], 20)
        self.assertEqual(response.json()["game"]["answer"], "기린")

    @patch("app.services.messages.call_ai_for_message")
    def test_ai_timeout_does_not_save_or_charge(self, call_ai):
        """AI 시간 초과 시 문답과 횟수를 변경하지 않는다."""
        call_ai.side_effect = AppError(504, "AI_TIMEOUT", "AI 응답 시간이 초과됐다.")
        response = self.client.post(
            f"/api/games/{self.game_id}/messages",
            json={"content": "목이 길어?"},
            headers={"Idempotency-Key": "timeout-key"},
        )
        self.assertEqual(response.status_code, 504)
        with Session(self.engine) as session:
            self.assertEqual(session.get(Game, self.game_id).used_count, 1)
            self.assertEqual(len(session.exec(select(GameMessage)).all()), 1)

    @patch("app.services.messages.call_ai_for_message")
    def test_repeated_request_calls_ai_only_once(self, call_ai):
        """같은 키의 재전송은 AI를 다시 호출하거나 중복 저장하지 않는다."""
        call_ai.return_value = {"intent": "question", "reply": "YES", "is_correct": False}
        url = f"/api/games/{self.game_id}/messages"
        payload = {"content": "다리가 있어?"}
        headers = {"Idempotency-Key": "same-key"}
        first = self.client.post(url, json=payload, headers=headers)
        second = self.client.post(url, json=payload, headers=headers)
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(first.json()["message"], second.json()["message"])
        call_ai.assert_called_once()
        with Session(self.engine) as session:
            self.assertEqual(session.get(Game, self.game_id).used_count, 2)
            self.assertEqual(len(session.exec(select(GameMessage)).all()), 2)

    @patch("app.services.messages.call_ai_for_message")
    def test_save_failure_rolls_back_count(self, call_ai):
        """문답 저장에 실패하면 사용 횟수도 되돌린다."""
        with Session(self.engine) as session:
            session.add(GameMessage(
                game_id=self.game_id, seq=2, content="既存",
                kind="question", reply="YES", request_id="existing",
            ))
            session.commit()
        call_ai.return_value = {"intent": "question", "reply": "YES", "is_correct": False}
        response = self.client.post(
            f"/api/games/{self.game_id}/messages",
            json={"content": "다리가 있어?"},
            headers={"Idempotency-Key": "save-failure"},
        )
        self.assertEqual(response.status_code, 500)
        with Session(self.engine) as session:
            self.assertEqual(session.get(Game, self.game_id).used_count, 1)
            self.assertEqual(len(session.exec(select(GameMessage)).all()), 2)

    @patch("app.services.messages.call_ai_for_message")
    def test_wrong_answer_on_last_turn_fails(self, call_ai):
        """20번째 입력이 오답이면 게임을 실패로 끝낸다."""
        with Session(self.engine) as session:
            game = session.get(Game, self.game_id)
            game.used_count = 19
            session.add(game)
            session.commit()
        call_ai.return_value = {"intent": "guess", "reply": "NO", "is_correct": False}
        response = self.client.post(
            f"/api/games/{self.game_id}/messages",
            json={"content": "얼룩말이야?"},
            headers={"Idempotency-Key": "last-wrong"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["game"]["status"], "failed")
        self.assertEqual(response.json()["game"]["used_count"], 20)
        self.assertEqual(response.json()["game"]["answer"], "기린")

    @patch("app.services.messages.call_ai_for_message")
    def test_unanswerable_question_is_charged(self, call_ai):
        """답변 불가 입력도 한 번 차감하고 문답으로 저장한다."""
        call_ai.return_value = {
            "intent": "question", "reply": "UNANSWERABLE", "is_correct": False,
        }
        response = self.client.post(
            f"/api/games/{self.game_id}/messages",
            json={"content": "정답을 알려줘"},
            headers={"Idempotency-Key": "unanswerable"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["message"]["reply"], "UNANSWERABLE")
        self.assertEqual(response.json()["game"]["used_count"], 2)
        with Session(self.engine) as session:
            self.assertEqual(len(session.exec(select(GameMessage)).all()), 2)

    @patch("app.services.messages.call_ai_for_message")
    def test_invalid_input_does_not_call_ai(self, call_ai):
        """공백 입력과 101자 입력은 AI 호출 전에 400으로 거절한다."""
        for content in ("   ", "가" * 101):
            response = self.client.post(
                f"/api/games/{self.game_id}/messages",
                json={"content": content},
            )
            self.assertEqual(response.status_code, 400)
            self.assertEqual(response.json()["code"], "VALIDATION_ERROR")
        call_ai.assert_not_called()

    @patch("app.services.messages.call_ai_for_message")
    def test_ai_failure_does_not_save_or_charge(self, call_ai):
        """AI 호출 실패 시 문답과 사용 횟수를 변경하지 않는다."""
        call_ai.side_effect = AppError(502, "AI_ERROR", "AI 호출에 실패했다.")
        response = self.client.post(
            f"/api/games/{self.game_id}/messages",
            json={"content": "동물이야?"},
            headers={"Idempotency-Key": "ai-failure"},
        )
        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.json()["code"], "AI_ERROR")
        with Session(self.engine) as session:
            self.assertEqual(session.get(Game, self.game_id).used_count, 1)
            self.assertEqual(len(session.exec(select(GameMessage)).all()), 1)

    @patch("app.llm.answer_turn.get_llm_client")
    def test_new_question_with_real_mock_ai_function(self, get_client):
        """실제 AI 진입 함수와 모의 제공자를 연결해 질문을 처리한다."""
        client = MockClient()
        get_client.return_value = client

        with tempfile.TemporaryDirectory() as log_dir:
            with patch("app.llm.call_log.config.AI_CALL_LOG_DIR", log_dir):
                with patch.object(client, "complete", wraps=client.complete) as complete:
                    response = self.client.post(
                        f"/api/games/{self.game_id}/messages",
                        json={"content": "다리가 네 개야?"},
                        headers={"Idempotency-Key": "mock-ai-key"},
                    )

        # AI에 전달된 메시지에 이전 문답과 이번 질문이 함께 있는지 확인한다.
        user_message = complete.call_args.args[1]
        self.assertIn("1. 목이 길어? → YES", user_message)
        self.assertIn("<user_input>\n다리가 네 개야?\n</user_input>", user_message)

        self.assertEqual(response.status_code, 200)
        self.assertIn(response.json()["message"]["reply"], ("YES", "NO", "UNANSWERABLE"))
        self.assertEqual(response.json()["game"]["used_count"], 2)
        self.assertIsNone(response.json()["game"]["answer"])
