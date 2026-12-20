import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.models import Game, GameMessage
from app import config
from app.llm.call_log import read_ai_calls
from app.llm.clients import AIError, AITimeoutError
from app.tests.jeong_yun_choi import test_message_concurrency as 기존실습


class GiveUpDuringAiTests(unittest.TestCase):
    setUp = 기존실습.MessageConcurrencyTests.setUp
    tearDown = 기존실습.MessageConcurrencyTests.tearDown

    def test_give_up_before_ai_failure(self):
        """포기 후 AI 오류와 시간 초과는 로그에 남기고 409를 반환한다."""
        for error_type, expected_status in ((AIError, "error"), (AITimeoutError, "timeout")):
            with self.subTest(error=error_type.__name__):
                started = threading.Event()
                release = threading.Event()

                class FakeClient:
                    model = "test"

                    def complete(self, system, user_message, timeout):
                        """포기를 기다린 뒤 지정한 AI 오류를 발생시킨다."""
                        started.set()
                        if not release.wait(timeout=10):
                            raise TimeoutError("테스트 대기 시간이 초과됐다.")
                        raise error_type("테스트용 AI 오류")

                with Session(self.engine) as session:
                    원본 = session.get(Game, self.game_id)
                    새게임 = Game(user_id=self.user_id, category_id=원본.category_id,
                               word_id=원본.word_id, used_count=3)
                    session.add(새게임)
                    session.commit()
                    게임번호 = 새게임.id

                def send_question():
                    """별도 요청으로 질문을 보낸다."""
                    with TestClient(self.app) as client:
                        return client.post(f"/api/games/{게임번호}/messages",
                                           json={"content": "다리가 있어?"})

                with patch("app.llm.answer_turn.get_llm_client", return_value=FakeClient()):
                    with patch.object(config, "AI_CALL_LOG_DIR", self.temp_dir.name):
                        with ThreadPoolExecutor(max_workers=1) as executor:
                            future = executor.submit(send_question)
                            try:
                                self.assertTrue(started.wait(timeout=10))
                                with TestClient(self.app) as client:
                                    response = client.post(f"/api/games/{게임번호}/give-up")
                                self.assertEqual(response.status_code, 200)
                            finally:
                                release.set()
                            question = future.result(timeout=10)
                        logs = read_ai_calls(game_id=게임번호)["items"]

                self.assertEqual(question.status_code, 409)
                self.assertEqual(question.json()["code"], "GAME_ENDED")
                self.assertEqual(len(logs), 1)
                self.assertEqual(logs[0]["status"], expected_status)
                with Session(self.engine) as session:
                    self.assertEqual(session.get(Game, 게임번호).status, "given_up")
                    self.assertEqual(session.get(Game, 게임번호).used_count, 3)
                    self.assertEqual(
                        session.exec(select(GameMessage).where(GameMessage.game_id == 게임번호)).all(), []
                    )

    def test_give_up_before_ai_returns(self):
        """포기가 먼저 저장되면 늦은 답변을 저장하거나 차감하지 않는다."""
        started = threading.Event()
        release = threading.Event()

        def fake_ai(**kwargs):
            """포기가 끝날 때까지 AI 응답을 기다린다."""
            started.set()
            if not release.wait(timeout=10):
                raise TimeoutError("테스트에서 AI 응답 대기가 초과됐다.")
            return {"intent": "question", "reply": "YES", "is_correct": False}

        def send_question():
            """별도 요청으로 질문을 전송한다."""
            with TestClient(self.app) as client:
                return client.post(
                    f"/api/games/{self.game_id}/messages",
                    json={"content": "다리가 있어?"},
                    headers={"Idempotency-Key": "give-up-test"},
                )

        with patch("app.services.messages.call_ai_for_message", side_effect=fake_ai):
            with ThreadPoolExecutor(max_workers=1) as executor:
                future = executor.submit(send_question)
                try:
                    self.assertTrue(started.wait(timeout=10))
                    with TestClient(self.app) as client:
                        give_up = client.post(f"/api/games/{self.game_id}/give-up")
                    self.assertEqual(give_up.status_code, 200)
                finally:
                    release.set()
                question = future.result(timeout=10)

        self.assertEqual(question.status_code, 409)
        self.assertEqual(question.json()["code"], "GAME_ENDED")
        with Session(self.engine) as session:
            game = session.get(Game, self.game_id)
            self.assertEqual(game.status, "given_up")
            self.assertEqual(game.used_count, 19)
            self.assertEqual(session.exec(select(GameMessage)).all(), [])
