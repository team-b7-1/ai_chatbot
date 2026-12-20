"""LLM 응답의 confidence 검사를 확인한다. LLM을 부르지 않는다.

LLM이 가끔 "confidence": "0.95"처럼 숫자를 글자로 보낸다. 숫자로 읽을 수 있으면 받고, 아니면 형식 오류로 본다.
실행: python -m unittest app.tests.leeaain.test_answer_parse
"""

import json
import unittest
from unittest import mock

from app.llm import answer_turn as module
from app.llm.clients.base import AIError, AIFormatError, LLMResult


def response(confidence) -> str:
    """confidence만 바꾼 LLM 응답 글자를 만든다."""
    return json.dumps(
        {"type": "QUESTION", "reply": "YES", "is_correct": False, "confidence": confidence, "reason": "고기가 들어간다"},
        ensure_ascii=False,
    )


class ConfidenceParseTest(unittest.TestCase):
    def test_number_is_accepted(self):
        for value in (0.95, 0, 1, 0.0, 1.0):
            with self.subTest(value=value):
                self.assertEqual(module._parse(response(value))["confidence"], float(value))

    def test_number_text_is_read_as_number(self):
        for text, expected in (("0.95", 0.95), ("1", 1.0), ("0", 0.0), (".5", 0.5), (" 0.95 ", 0.95)):
            with self.subTest(text=text):
                confidence = module._parse(response(text))["confidence"]
                self.assertEqual(confidence, expected)
                self.assertIsInstance(confidence, float)

    def test_text_that_is_not_a_number_is_rejected(self):
        for text in ("높음", "", " ", "95%", "0.95점", "0,95", "nan", "inf", "1e-1", "0_1", "-0.5", "+0.5"):
            with self.subTest(text=text):
                with self.assertRaises(AIFormatError):
                    module._parse(response(text))

    def test_out_of_range_is_rejected(self):
        for value in (1.5, -0.1, "1.5", "2"):
            with self.subTest(value=value):
                with self.assertRaises(AIFormatError):
                    module._parse(response(value))

    def test_other_types_are_rejected(self):
        for value in (True, False, None, [0.95], {"value": 0.95}):
            with self.subTest(value=value):
                with self.assertRaises(AIFormatError):
                    module._parse(response(value))

    def test_nan_literal_is_rejected(self):
        text = '{"type": "QUESTION", "reply": "YES", "is_correct": false, "confidence": NaN, "reason": "근거"}'
        with self.assertRaises(AIFormatError):
            module._parse(text)


class FakeClient:
    """정해 둔 글자를 순서대로 돌려주는 가짜 LLM."""

    model = "fake-model"

    def __init__(self, texts: list[str]):
        self.texts = list(texts)
        self.calls = 0

    def complete(self, system: str, user_message: str, timeout: float) -> LLMResult:
        self.calls += 1
        return LLMResult(text=self.texts.pop(0), model=self.model, latency_ms=10)


class AnswerTurnTest(unittest.TestCase):
    def call(self, client: FakeClient) -> dict:
        with mock.patch.object(module, "get_llm_client", return_value=client), \
                mock.patch("app.llm.call_log.write_ai_call"):
            return module.answer_turn("음식", "짜장면", [], "고기가 들어가?", "req-1", 1, 7)

    def test_number_text_succeeds_without_retry(self):
        client = FakeClient([response("0.95")])
        result = self.call(client)
        self.assertEqual(client.calls, 1)
        self.assertEqual(result["confidence"], 0.95)
        self.assertEqual(result["reply"], "YES")

    def test_broken_confidence_still_fails_after_one_retry(self):
        client = FakeClient([response("높음"), response("높음")])
        with self.assertRaises(AIError):
            self.call(client)
        self.assertEqual(client.calls, 2)


if __name__ == "__main__":
    unittest.main()
