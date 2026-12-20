"""관리자 API 13·14번 테스트: 임시 DB와 임시 AI 호출 로그 파일로 응답을 확인한다."""
import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from app import config
from app.db import get_session
from app.deps import get_current_user
from app.errors import register_error_handlers
from app.models import Category, Game, GameMessage, User, Word
from app.routers.admin import router


def log_line(created_at, request_id, user_id, game_id, status="success", reason=None, attempt=1):
    """AI 호출 로그 한 줄 (app/llm/call_log.py의 14개 항목)"""
    ok = status == "success"
    return json.dumps({
        "created_at": created_at, "request_id": request_id, "user_id": user_id, "game_id": game_id,
        "model": "test-model", "attempt": attempt, "status": status, "latency_ms": 800,
        "error_code": None if ok else "AI_TIMEOUT",
        "intent": "question" if ok else None, "reply": "YES" if ok else None,
        "confidence": 0.9 if ok else None, "reason": reason,
        "detail": None if ok else "LLM 응답 시간 초과 (10초)",
    }, ensure_ascii=False)


class AdminGameDetailAndLogsTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        SQLModel.metadata.create_all(self.engine)
        base = datetime(2026, 12, 20, tzinfo=timezone.utc)
        with Session(self.engine) as session:
            admin = User(email="admin@example.com", password_hash="hash", nickname="관리자", role="admin")
            kim = User(email="kim@example.com", password_hash="hash", nickname="기린박사")
            animal = Category(code="animal", name="동물", description="동물")
            session.add_all([admin, kim, animal])
            session.flush()
            giraffe = Word(category_id=animal.id, word="기린", level="쉬움")
            session.add(giraffe)
            session.flush()
            game = Game(user_id=kim.id, category_id=animal.id, word_id=giraffe.id, status="in_progress",
                        used_count=2, started_at=base)
            session.add(game)
            session.flush()
            session.add_all([
                GameMessage(game_id=game.id, seq=1, content="포유류야?", kind="question", reply="YES",
                            request_id="req-1", created_at=base + timedelta(minutes=1)),
                GameMessage(game_id=game.id, seq=2, content="목이 길어?", kind="question", reply="YES",
                            request_id="req-2", created_at=base + timedelta(minutes=2)),
            ])
            session.commit()
            self.admin_id, self.kim_id, self.game_id = admin.id, kim.id, game.id

        # 임시 로그 폴더: 12/19에 2줄, 12/20에 3줄 (req-2는 시간 초과 뒤 재시도 성공)
        self.log_dir = tempfile.TemporaryDirectory()
        g, u = self.game_id, self.kim_id
        Path(self.log_dir.name, "2026-12-19.jsonl").write_text("\n".join([
            log_line("2026-12-19T10:00:00+09:00", "old-1", u, 99, reason="다른 게임"),
            log_line("2026-12-19T10:01:00+09:00", "old-2", u, 99, reason="다른 게임"),
        ]) + "\n", encoding="utf-8")
        Path(self.log_dir.name, "2026-12-20.jsonl").write_text("\n".join([
            log_line("2026-12-20T09:01:00+09:00", "req-1", u, g, reason="기린은 포유류"),
            log_line("2026-12-20T09:02:00+09:00", "req-2", u, g, status="timeout"),
            log_line("2026-12-20T09:02:10+09:00", "req-2", u, g, reason="기린은 목이 길다", attempt=2),
        ]) + "\n", encoding="utf-8")
        self.log_patch = patch.object(config, "AI_CALL_LOG_DIR", self.log_dir.name)
        self.log_patch.start()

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
        self.log_patch.stop()
        self.log_dir.cleanup()
        self.engine.dispose()

    # ---------- 13. 게임 대화 내용 ----------

    def test_detail_has_reason_per_message(self):
        data = self.client.get(f"/api/admin/games/{self.game_id}").json()
        self.assertEqual([(m["seq"], m["reason"]) for m in data["messages"]],
                         [(1, "기린은 포유류"), (2, "기린은 목이 길다")])  # 재시도 성공한 근거를 쓴다

    def test_detail_shows_answer_and_user_even_in_progress(self):
        data = self.client.get(f"/api/admin/games/{self.game_id}").json()
        self.assertEqual((data["status"], data["answer"]), ("in_progress", "기린"))
        self.assertEqual(data["user"], {"id": self.kim_id, "nickname": "기린박사"})
        self.assertEqual(data["remaining_count"], 18)
        self.assertEqual(set(data["messages"][0]), {"seq", "content", "kind", "reply", "reason", "created_at"})

    def test_detail_reason_is_null_without_log(self):
        with patch.object(config, "AI_CALL_LOG_DIR", str(Path(self.log_dir.name, "empty"))):
            data = self.client.get(f"/api/admin/games/{self.game_id}").json()
        self.assertEqual([m["reason"] for m in data["messages"]], [None, None])

    def test_detail_missing_game_is_404(self):
        res = self.client.get("/api/admin/games/9999")
        self.assertEqual((res.status_code, res.json()["code"]), (404, "NOT_FOUND"))

    # ---------- 14. AI 호출 로그 ----------

    def test_logs_newest_first_with_all_fields(self):
        data = self.client.get("/api/admin/logs").json()
        self.assertEqual((data["limit"], data["next_cursor"]), (100, None))
        self.assertEqual([log["request_id"] for log in data["items"]], ["req-2", "req-2", "req-1", "old-2", "old-1"])
        self.assertEqual(len(data["items"][0]), 14)
        self.assertEqual(data["items"][0]["created_at"], "2026-12-20T09:02:10+09:00")

    def test_logs_cursor_pages_without_duplicates(self):
        first = self.client.get("/api/admin/logs?limit=2").json()
        self.assertEqual(first["next_cursor"], "2026-12-20:2")
        second = self.client.get(f"/api/admin/logs?limit=2&before={first['next_cursor']}").json()
        third = self.client.get(f"/api/admin/logs?limit=2&before={second['next_cursor']}").json()
        seen = [log["created_at"] for page in (first, second, third) for log in page["items"]]
        self.assertEqual(len(seen), 5)
        self.assertEqual(len(set(seen)), 5)
        self.assertIsNone(third["next_cursor"])

    def test_logs_filters(self):
        data = self.client.get(f"/api/admin/logs?game_id={self.game_id}&status=timeout").json()
        self.assertEqual([(log["request_id"], log["error_code"]) for log in data["items"]], [("req-2", "AI_TIMEOUT")])

    def test_logs_show_detail_only_for_failed_calls(self):
        """실패한 호출에는 사유(detail)가 있고, 성공한 호출에는 없다 (CM71-102)."""
        data = self.client.get(f"/api/admin/logs?game_id={self.game_id}").json()
        details = {(log["request_id"], log["status"]): log["detail"] for log in data["items"]}
        self.assertEqual(details[("req-2", "timeout")], "LLM 응답 시간 초과 (10초)")
        self.assertIsNone(details[("req-2", "success")])

    def test_logs_without_detail_field_return_null(self):
        """detail 항목이 생기기 전에 쌓인 로그도 그대로 읽힌다."""
        old_line = json.dumps({"created_at": "2026-12-19T09:00:00+09:00", "request_id": "legacy", "user_id": 1, "game_id": 1,
                               "model": "m", "attempt": 1, "status": "error", "latency_ms": 5, "error_code": "AI_ERROR",
                               "intent": None, "reply": None, "confidence": None, "reason": None})
        with open(Path(config.AI_CALL_LOG_DIR) / "2026-12-19.jsonl", "a", encoding="utf-8") as f:
            f.write(old_line + "\n")
        data = self.client.get("/api/admin/logs?status=error").json()
        legacy = [log for log in data["items"] if log["request_id"] == "legacy"]
        self.assertEqual(len(legacy), 1)
        self.assertIsNone(legacy[0]["detail"])
        self.assertEqual(len(legacy[0]), 14)

    def test_logs_bad_cursor_is_400_invalid_cursor(self):
        for before in ("abc", "2026-12-14:5", "2026-12-20:999", "2026-13-01:1"):
            res = self.client.get(f"/api/admin/logs?before={before}")
            self.assertEqual((res.status_code, res.json()["code"]), (400, "INVALID_CURSOR"), before)

    def test_logs_bad_limit_or_status_is_400(self):
        for query in ("limit=0", "limit=101", "status=won"):
            res = self.client.get(f"/api/admin/logs?{query}")
            self.assertEqual((res.status_code, res.json()["code"]), (400, "VALIDATION_ERROR"), query)

    # ---------- 권한 ----------

    def test_normal_user_gets_403(self):
        self.login_as = self.kim_id
        for path in (f"/api/admin/games/{self.game_id}", "/api/admin/logs"):
            res = self.client.get(path)
            self.assertEqual((res.status_code, res.json()["code"]), (403, "FORBIDDEN"), path)


if __name__ == "__main__":
    unittest.main()