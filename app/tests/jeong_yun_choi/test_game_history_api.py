import unittest
from sqlmodel import Session
from app.main import app as 실제앱
from app.models import Game, User
from app.deps import get_current_user
from app.tests.jeong_yun_choi import test_message_api_replay as 기존실습


class GameHistoryTests(unittest.TestCase):
    def setUp(self):
        """임시 DB와 실제 앱의 라우터를 준비한다."""
        기존실습.MessageReplayApiTests.setUp(self)
        self.app.include_router(실제앱.router)

    tearDown = 기존실습.MessageReplayApiTests.tearDown

    def test_list_hides_answer_and_supports_filter(self):
        """진행 중 정답을 숨기고 상태별 목록을 조회한다."""
        response = self.client.get("/api/games?status=in_progress&limit=1&offset=0")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["total"], 1)
        self.assertIsNone(data["items"][0]["answer"])

    def test_stats_counts_and_empty_rate(self):
        """종료된 게임이 없으면 성공률을 0으로 반환한다."""
        response = self.client.get("/api/me/stats")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["in_progress"], 1)
        self.assertEqual(response.json()["success_rate"], 0)

    def test_finished_game_is_counted(self):
        """완료된 게임은 성공 횟수와 성공률에 반영한다."""
        with Session(self.engine) as session:
            game = session.get(Game, self.game_id)
            game.status = "success"
            session.add(game)
            session.commit()
        data = self.client.get("/api/me/stats").json()
        self.assertEqual(data["success"], 1)
        self.assertEqual(data["success_rate"], 1)

    def test_other_users_games_are_excluded(self):
        """다른 사용자의 게임을 목록과 전적에서 제외한다."""
        with Session(self.engine) as session:
            game = session.get(Game, self.game_id)
            other = User(email="other@example.com", password_hash="해시", nickname="다른사용자")
            session.add(other)
            session.flush()
            session.add(Game(user_id=other.id, category_id=game.category_id,
                             word_id=game.word_id, status="success"))
            session.commit()
        self.assertEqual(self.client.get("/api/games").json()["total"], 1)
        self.assertEqual(self.client.get("/api/me/stats").json()["total"], 1)

    def test_filter_and_pagination(self):
        """상태 필터와 페이지 범위를 적용한다."""
        with Session(self.engine) as session:
            game = session.get(Game, self.game_id)
            session.add(Game(user_id=self.user_id, category_id=game.category_id,
                             word_id=game.word_id, status="failed"))
            session.commit()
        data = self.client.get("/api/games?status=failed&limit=1&offset=0").json()
        self.assertEqual(data["total"], 1)
        self.assertEqual(data["items"][0]["status"], "failed")
        self.assertEqual(data["items"][0]["answer"], "기린")
        self.assertEqual(self.client.get("/api/games?limit=101").status_code, 400)

    def test_mixed_finished_stats(self):
        """성공률 계산에서 진행 중 게임을 분모에서 제외한다."""
        with Session(self.engine) as session:
            game = session.get(Game, self.game_id)
            for status in ("success", "failed", "given_up"):
                session.add(Game(user_id=self.user_id, category_id=game.category_id,
                                 word_id=game.word_id, status=status))
            session.commit()
        data = self.client.get("/api/me/stats").json()
        self.assertEqual(data["total"], 4)
        self.assertEqual(data["success_rate"], 0.33)

    def test_without_login(self):
        """로그인하지 않은 사용자의 목록과 전적 조회를 거절한다."""
        self.app.dependency_overrides.pop(get_current_user)
        self.assertEqual(self.client.get("/api/games").status_code, 401)
        self.assertEqual(self.client.get("/api/me/stats").status_code, 401)
