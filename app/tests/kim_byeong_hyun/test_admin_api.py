"""관리자 API 11·12번 테스트: 임시 DB에 사용자·게임을 넣고 응답을 확인한다."""
import unittest
from datetime import datetime, timedelta, timezone

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from app.db import get_session
from app.deps import get_current_user
from app.errors import register_error_handlers
from app.models import Category, Game, User, Word
from app.routers.admin import router


class AdminApiTests(unittest.TestCase):
    def setUp(self):
        """임시 DB에 관리자 1명, 사용자 2명, 게임 3판을 넣는다."""
        self.engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        SQLModel.metadata.create_all(self.engine)

        base = datetime(2026, 12, 19, tzinfo=timezone.utc)
        with Session(self.engine) as session:
            admin = User(email="admin@example.com", password_hash="hash", nickname="관리자", role="admin", created_at=base)
            kim = User(email="kim@example.com", password_hash="hash", nickname="기린박사", created_at=base + timedelta(hours=1))
            lee = User(email="lee@example.com", password_hash="hash", nickname="새내기", created_at=base + timedelta(hours=2))
            animal = Category(code="animal", name="동물", description="동물")
            session.add_all([admin, kim, lee, animal])
            session.flush()
            giraffe = Word(category_id=animal.id, word="기린", level="쉬움")
            session.add(giraffe)
            session.flush()
            session.add_all([
                Game(user_id=kim.id, category_id=animal.id, word_id=giraffe.id, status="success", used_count=8,
                     started_at=base + timedelta(hours=3), ended_at=base + timedelta(hours=3, minutes=5)),
                Game(user_id=kim.id, category_id=animal.id, word_id=giraffe.id, status="in_progress", used_count=2,
                     started_at=base + timedelta(hours=4)),
                Game(user_id=lee.id, category_id=animal.id, word_id=giraffe.id, status="given_up", used_count=5,
                     started_at=base + timedelta(hours=5), ended_at=base + timedelta(hours=5, minutes=1)),
            ])
            session.commit()
            self.admin_id, self.kim_id, self.lee_id = admin.id, kim.id, lee.id

        self.login_as = self.admin_id

        def get_test_session():
            with Session(self.engine) as session:
                yield session

        def get_test_user():
            with Session(self.engine) as session:
                return session.get(User, self.login_as)

        app = FastAPI()
        app.include_router(router)
        register_error_handlers(app)
        app.dependency_overrides[get_session] = get_test_session
        app.dependency_overrides[get_current_user] = get_test_user
        self.client = TestClient(app)

    def tearDown(self):
        self.client.close()
        self.engine.dispose()

    # ---------- 11. 사용자 목록 ----------

    def test_users_page_and_game_count(self):
        data = self.client.get("/api/admin/users").json()
        self.assertEqual((data["total"], data["limit"], data["offset"]), (3, 20, 0))
        # 최근 가입한 순, 게임이 없는 관리자도 0으로 나온다
        self.assertEqual([(u["nickname"], u["game_count"]) for u in data["items"]], [("새내기", 1), ("기린박사", 2), ("관리자", 0)])
        self.assertEqual(set(data["items"][0]), {"id", "email", "nickname", "role", "created_at", "game_count"})

    def test_users_never_include_password_hash(self):
        self.assertNotIn("password", self.client.get("/api/admin/users").text)

    def test_users_paging(self):
        data = self.client.get("/api/admin/users?limit=2&offset=2").json()
        self.assertEqual(data["total"], 3)
        self.assertEqual([u["nickname"] for u in data["items"]], ["관리자"])

    def test_users_time_has_timezone(self):
        created_at = self.client.get("/api/admin/users").json()["items"][0]["created_at"]
        self.assertTrue(created_at.endswith("Z") or "+" in created_at[10:], created_at)

    def test_bad_limit_is_400(self):
        for query in ("limit=0", "limit=101", "offset=-1", "limit=abc"):
            res = self.client.get(f"/api/admin/users?{query}")
            self.assertEqual((res.status_code, res.json()["code"]), (400, "VALIDATION_ERROR"), query)

    # ---------- 12. 게임 기록 ----------

    def test_games_all_newest_first(self):
        data = self.client.get("/api/admin/games").json()
        self.assertEqual(data["total"], 3)
        self.assertEqual([g["status"] for g in data["items"]], ["given_up", "in_progress", "success"])
        game = data["items"][0]
        self.assertEqual(set(game), {"id", "category", "status", "used_count", "max_count", "answer", "started_at", "ended_at", "user"})
        self.assertEqual(game["category"], {"code": "animal", "name": "동물"})
        self.assertEqual(game["user"], {"id": self.lee_id, "nickname": "새내기"})

    def test_games_show_answer_even_in_progress(self):
        in_progress = self.client.get("/api/admin/games?status=in_progress").json()["items"][0]
        self.assertEqual(in_progress["answer"], "기린")
        self.assertIsNone(in_progress["ended_at"])

    def test_games_filter_by_user_and_status(self):
        data = self.client.get(f"/api/admin/games?user_id={self.kim_id}").json()
        self.assertEqual(data["total"], 2)
        self.assertTrue(all(g["user"]["id"] == self.kim_id for g in data["items"]))
        data = self.client.get(f"/api/admin/games?user_id={self.kim_id}&status=success").json()
        self.assertEqual((data["total"], data["items"][0]["used_count"]), (1, 8))

    def test_games_paging_total_is_filtered_count(self):
        data = self.client.get("/api/admin/games?limit=1&offset=1").json()
        self.assertEqual((data["total"], len(data["items"]), data["items"][0]["status"]), (3, 1, "in_progress"))

    def test_games_bad_status_is_400(self):
        res = self.client.get("/api/admin/games?status=won")
        self.assertEqual((res.status_code, res.json()["code"]), (400, "VALIDATION_ERROR"))

    # ---------- 권한 ----------

    def test_normal_user_gets_403(self):
        self.login_as = self.kim_id
        for path in ("/api/admin/users", "/api/admin/games"):
            res = self.client.get(path)
            self.assertEqual((res.status_code, res.json()["code"]), (403, "FORBIDDEN"), path)


if __name__ == "__main__":
    unittest.main()