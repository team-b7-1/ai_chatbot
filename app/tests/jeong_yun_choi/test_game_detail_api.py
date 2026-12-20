from app.tests.jeong_yun_choi import test_message_api_replay as 기존실습
from app.models import Game, GameMessage, User
from app.deps import get_current_user
from sqlmodel import Session
import unittest


class GameDetailTests(unittest.TestCase):
    setUp = 기존실습.MessageReplayApiTests.setUp
    tearDown = 기존실습.MessageReplayApiTests.tearDown

    def test_own_game_and_messages(self):
        """본인의 진행 중 게임과 순서대로 정렬된 문답을 조회한다."""
        with Session(self.engine) as session:
            session.add(GameMessage(
                game_id=self.game_id, seq=2, content="물에 살아?",
                kind="question", reply="NO", request_id="두번째",
            ))
            session.commit()
        response = self.client.get(f"/api/games/{self.game_id}")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIsNone(data["answer"])
        self.assertEqual([m["seq"] for m in data["messages"]], [1, 2])
        self.assertEqual(data["category"]["code"], "animal")
        self.assertEqual(data["remaining_count"], 19)
        self.assertNotIn("idempotency_key", data["messages"][0])

    def test_finished_game_shows_answer(self):
        """종료된 본인 게임의 정답을 공개한다."""
        with Session(self.engine) as session:
            game = session.get(Game, self.game_id)
            game.status = "success"
            session.add(game)
            session.commit()
        response = self.client.get(f"/api/games/{self.game_id}")
        self.assertEqual(response.json()["answer"], "기린")

    def test_missing_and_other_users_game(self):
        """없는 게임과 다른 사용자의 게임을 404로 처리한다."""
        missing = self.client.get("/api/games/99999")
        self.assertEqual(missing.status_code, 404)
        self.assertEqual(missing.json()["code"], "NOT_FOUND")
        self.app.dependency_overrides[get_current_user] = lambda: User(id=99999)
        other = self.client.get(f"/api/games/{self.game_id}")
        self.assertEqual(other.status_code, 404)
        self.assertEqual(other.json()["code"], "NOT_FOUND")

    def test_without_login(self):
        """로그인하지 않은 사용자의 조회를 거절한다."""
        self.app.dependency_overrides.pop(get_current_user)
        response = self.client.get(f"/api/games/{self.game_id}")
        self.assertEqual(response.status_code, 401)
