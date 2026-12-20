"""AI 호출 로그 파일에 실패 사유(detail)가 남는지 확인한다 (CM71-102). LLM을 부르지 않는다.

실행: python -m unittest app.tests.common.test_ai_call_detail
"""

import json
import tempfile
import unittest
from unittest import mock

from app import config
from app.llm import answer_turn as module
from app.llm.call_log import FIELDS, read_ai_calls
from app.llm.clients.base import AIError, LLMResult


def response(confidence) -> str:
    return json.dumps(
        {"type": "QUESTION", "reply": "YES", "is_correct": False, "confidence": confidence, "reason": "고기가 들어간다"},
        ensure_ascii=False,
    )


class FakeClient:
    """정해 둔 글자를 순서대로 돌려주는 가짜 LLM."""

    model = "fake-model"

    def __init__(self, texts: list[str]):
        self.texts = list(texts)

    def complete(self, system: str, user_message: str, timeout: float) -> LLMResult:
        return LLMResult(text=self.texts.pop(0), model=self.model, latency_ms=10)


class AiCallDetailTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        patcher = mock.patch.object(config, "AI_CALL_LOG_DIR", folder.name)
        patcher.start()
        self.addCleanup(patcher.stop)

    def call(self, texts: list[str], request_id: str) -> None:
        with mock.patch.object(module, "get_llm_client", return_value=FakeClient(texts)):
            module.answer_turn("음식", "짬뽕", [], "고기가 들어가?", request_id, 1, 7)

    def test_failed_call_keeps_detail_for_each_attempt(self):
        with self.assertRaises(AIError):
            self.call([response("높음"), response("높음")], "req-fail")

        logs = read_ai_calls(request_id="req-fail")["items"]
        self.assertEqual([log["attempt"] for log in logs], [2, 1])
        for log in logs:
            self.assertEqual(log["status"], "error")
            self.assertEqual(log["error_code"], "AI_INVALID_RESPONSE")
            self.assertEqual(log["detail"], "confidence가 0~1의 숫자가 아니다")
            self.assertIsNone(log["reason"])

    def test_successful_call_has_no_detail(self):
        self.call([response(0.95)], "req-ok")

        log = read_ai_calls(request_id="req-ok")["items"][0]
        self.assertEqual(log["status"], "success")
        self.assertEqual(log["reason"], "고기가 들어간다")
        self.assertIsNone(log["detail"])

    def test_retry_that_succeeds_keeps_first_failure_detail(self):
        self.call([response("높음"), response(0.9)], "req-retry")

        logs = read_ai_calls(request_id="req-retry")["items"]
        self.assertEqual([(log["attempt"], log["status"]) for log in logs], [(2, "success"), (1, "error")])
        self.assertIsNone(logs[0]["detail"])
        self.assertEqual(logs[1]["detail"], "confidence가 0~1의 숫자가 아니다")

    def test_every_line_has_all_fields(self):
        self.call([response(0.95)], "req-fields")

        log = read_ai_calls(request_id="req-fields")["items"][0]
        self.assertEqual(tuple(log), FIELDS)
        self.assertEqual(len(FIELDS), 14)


if __name__ == "__main__":
    unittest.main()
