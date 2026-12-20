"""read_ai_calls 커서 조회 테스트 (CM71-95).

임시 폴더에 가짜 로그 파일을 만들고 읽는다. 실제 logs/ai_calls 폴더와 LLM은 쓰지 않는다.
실행: python -m unittest app.tests.leeaain.test_call_log
"""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from app import config
from app.llm.call_log import InvalidCursorError, read_ai_calls


class ReadAiCallsTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        patcher = mock.patch.object(config, "AI_CALL_LOG_DIR", folder.name)
        patcher.start()
        self.addCleanup(patcher.stop)

    def write(self, day: str, count: int, **values) -> None:
        """day 날짜 파일에 로그 count줄을 쓴다. request_id는 "<day>#<줄 번호>"."""
        lines = [
            json.dumps({"request_id": f"{day}#{n}", "user_id": 1, "game_id": 1, "status": "success", **values})
            for n in range(1, count + 1)
        ]
        (self.folder / f"{day}.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")

    def ids(self, page: dict) -> list[str]:
        return [item["request_id"] for item in page["items"]]

    def read_all_pages(self, **filters) -> list[str]:
        """next_cursor를 따라가며 끝까지 읽는다."""
        found, cursor = [], None
        while True:
            page = read_ai_calls(before=cursor, **filters)
            found += self.ids(page)
            cursor = page["next_cursor"]
            if cursor is None:
                return found

    # --- 정상 조회 ---

    def test_no_log_folder_returns_empty(self):
        with mock.patch.object(config, "AI_CALL_LOG_DIR", str(self.folder / "missing")):
            self.assertEqual(read_ai_calls(), {"items": [], "next_cursor": None})

    def test_newest_first(self):
        self.write("2026-12-13", 3)
        self.write("2026-12-15", 2)
        page = read_ai_calls()
        self.assertEqual(
            self.ids(page),
            ["2026-12-15#2", "2026-12-15#1", "2026-12-13#3", "2026-12-13#2", "2026-12-13#1"],
        )
        self.assertIsNone(page["next_cursor"])

    def test_limit_and_next_cursor(self):
        self.write("2026-12-15", 5)
        page = read_ai_calls(limit=2)
        self.assertEqual(self.ids(page), ["2026-12-15#5", "2026-12-15#4"])
        self.assertEqual(page["next_cursor"], "2026-12-15:4")  # items의 마지막 기록 위치

        page = read_ai_calls(limit=2, before=page["next_cursor"])
        self.assertEqual(self.ids(page), ["2026-12-15#3", "2026-12-15#2"])

    def test_page_continues_into_older_file_and_skips_missing_day(self):
        self.write("2026-12-13", 150)
        self.write("2026-12-15", 20)  # 12/14 파일은 없다
        page = read_ai_calls()  # 기본 limit 100
        self.assertEqual(len(page["items"]), 100)
        self.assertEqual(self.ids(page)[19:21], ["2026-12-15#1", "2026-12-13#150"])
        self.assertEqual(page["next_cursor"], "2026-12-13:71")

    def test_all_pages_have_no_duplicate_or_gap(self):
        self.write("2026-12-13", 150)
        self.write("2026-12-15", 20)
        found = self.read_all_pages(limit=30)
        expected = [f"2026-12-15#{n}" for n in range(20, 0, -1)] + [f"2026-12-13#{n}" for n in range(150, 0, -1)]
        self.assertEqual(found, expected)

    def test_last_page_with_exactly_limit_items_has_no_cursor(self):
        self.write("2026-12-15", 4)
        page = read_ai_calls(limit=2, before="2026-12-15:3")
        self.assertEqual(self.ids(page), ["2026-12-15#2", "2026-12-15#1"])
        self.assertIsNone(page["next_cursor"])

    def test_before_first_line_moves_to_older_file(self):
        self.write("2026-12-13", 2)
        self.write("2026-12-15", 2)
        self.assertEqual(self.ids(read_ai_calls(before="2026-12-15:1")), ["2026-12-13#2", "2026-12-13#1"])
        self.assertEqual(read_ai_calls(before="2026-12-13:1"), {"items": [], "next_cursor": None})

    def test_new_log_does_not_shift_next_page(self):
        self.write("2026-12-15", 4)
        first = read_ai_calls(limit=2)
        self.write("2026-12-15", 6)  # 조회 중에 새 로그 2줄이 끝에 붙었다
        second = read_ai_calls(limit=2, before=first["next_cursor"])
        self.assertEqual(self.ids(second), ["2026-12-15#2", "2026-12-15#1"])

    def test_limit_none_returns_everything(self):
        self.write("2026-12-13", 150)
        page = read_ai_calls(game_id=1, status="success", limit=None)
        self.assertEqual(len(page["items"]), 150)
        self.assertIsNone(page["next_cursor"])

    # --- 필터 ---

    def test_filter_with_cursor(self):
        lines = [
            json.dumps({"request_id": str(n), "status": "error" if n % 2 else "success", "user_id": 1, "game_id": 1})
            for n in range(1, 11)
        ]
        (self.folder / "2026-12-15.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")

        page = read_ai_calls(status="error", limit=2)
        self.assertEqual(self.ids(page), ["9", "7"])
        self.assertEqual(page["next_cursor"], "2026-12-15:7")  # 필터와 상관없이 파일의 실제 줄 번호
        self.assertEqual(self.read_all_pages(status="error", limit=2), ["9", "7", "5", "3", "1"])
        self.assertEqual(self.ids(read_ai_calls(request_id="4")), ["4"])
        self.assertEqual(read_ai_calls(user_id=99)["items"], [])

    # --- 깨진 파일 ---

    def test_blank_and_broken_lines_are_skipped_but_counted(self):
        text = '{"request_id": "a"}\n\n{깨진 줄\n123\n{"request_id": "b"}\n'
        (self.folder / "2026-12-15.jsonl").write_text(text, encoding="utf-8")
        page = read_ai_calls(limit=1)
        self.assertEqual(self.ids(page), ["b"])
        self.assertEqual(page["next_cursor"], "2026-12-15:5")  # 빈 줄과 깨진 줄도 줄 번호에는 들어간다
        self.assertEqual(self.ids(read_ai_calls(before="2026-12-15:5")), ["a"])

    def test_other_line_break_inside_text_does_not_shift_line_number(self):
        lines = [
            json.dumps({"request_id": "a", "reason": "줄 바꿈"}, ensure_ascii=False),
            json.dumps({"request_id": "b"}),
        ]
        (self.folder / "2026-12-15.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
        page = read_ai_calls(limit=1)
        self.assertEqual(page["next_cursor"], "2026-12-15:2")
        self.assertEqual(self.ids(read_ai_calls(before="2026-12-15:2")), ["a"])

    def test_file_not_named_by_day_is_ignored(self):
        self.write("2026-12-15", 1)
        (self.folder / "backup.jsonl").write_text('{"request_id": "x"}\n', encoding="utf-8")
        self.assertEqual(self.ids(read_ai_calls()), ["2026-12-15#1"])

    # --- 잘못된 커서 ---

    def test_invalid_cursor(self):
        self.write("2026-12-15", 3)
        cases = {
            "형식이 틀림": ["abc", "", "2026-12-15", "2026-12-15:", "2026-12-15:x", "2026-12-15:-3", " 2026-12-15:1"],
            "달력에 없는 날짜": ["2026-13-40:5", "2026-02-30:1"],
            "줄 번호가 0 이하": ["2026-12-15:0"],
            "그 위치에 로그가 없음": ["2026-12-14:1", "2026-12-15:4"],
        }
        for reason, cursors in cases.items():
            for cursor in cursors:
                with self.subTest(reason=reason, cursor=cursor):
                    with self.assertRaises(InvalidCursorError):
                        read_ai_calls(before=cursor)

    def test_invalid_cursor_is_value_error(self):
        with self.assertRaises(ValueError):
            read_ai_calls(before="abc")

    def test_last_line_cursor_is_valid(self):
        self.write("2026-12-15", 3)
        self.assertEqual(self.ids(read_ai_calls(before="2026-12-15:3")), ["2026-12-15#2", "2026-12-15#1"])

    def test_limit_below_one_is_rejected(self):
        with self.assertRaises(ValueError):
            read_ai_calls(limit=0)


if __name__ == "__main__":
    unittest.main()
