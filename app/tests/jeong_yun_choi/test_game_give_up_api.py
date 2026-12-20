import unittest
from sqlmodel import Session
from app.deps import get_current_user
from app.models import Game, User
from app.tests.jeong_yun_choi import test_message_api_replay as 기존실습


class GiveUpApiTests(unittest.TestCase):
    setUp = 기존실습.MessageReplayApiTests.setUp
    tearDown = 기존실습.MessageReplayApiTests.tearDown

    def test_owner_can_give_up(self):
        """본인의 게임을 포기하고 결과와 정답을 반환한다."""
        response = self.client.post(f"/api/games/{self.game_id}/give-up")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "given_up")
        self.assertEqual(response.json()["answer"], "기린")
        self.assertIsNotNone(response.json()["ended_at"])
        self.assertEqual(response.json()["used_count"], 1)
        self.assertEqual(response.json()["remaining_count"], 19)
        with Session(self.engine) as session:
            self.assertEqual(session.get(Game, self.game_id).status, "given_up")
        again = self.client.post(f"/api/games/{self.game_id}/give-up")
        self.assertEqual(again.status_code, 409)
        self.assertEqual(again.json()["code"], "GAME_ENDED")

    def test_ended_game_returns_409(self):
        """종료된 게임은 다시 포기할 수 없다."""
        with Session(self.engine) as session:
            game = session.get(Game, self.game_id)
            game.status = "success"
            session.add(game)
            session.commit()
        response = self.client.post(f"/api/games/{self.game_id}/give-up")
        self.assertEqual(response.status_code, 409)

    def test_missing_and_other_game_return_404(self):
        """없는 게임과 다른 사람의 게임은 404로 처리한다."""
        response = self.client.post("/api/games/99999/give-up")
        self.assertEqual(response.status_code, 404)
        self.app.dependency_overrides[get_current_user] = lambda: User(id=99999)
        response = self.client.post(f"/api/games/{self.game_id}/give-up")
        self.assertEqual(response.status_code, 404)

    def test_without_login(self):
        """로그인하지 않은 요청은 거절한다."""
        self.app.dependency_overrides.pop(get_current_user)
        response = self.client.post(f"/api/games/{self.game_id}/give-up")
        self.assertEqual(response.status_code, 401)
