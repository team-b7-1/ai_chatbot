import unittest
from unittest.mock import patch

from app.errors import AppError
from app.llm.clients import AIError, AITimeoutError
from app.services.messages import call_ai_for_message


class MessageAiTests(unittest.TestCase):
    def setUp(self):
        """AI 함수에 전달할 실습용 값을 준비한다."""
        self.arguments = {
            "category": "동물",
            "answer": "기린",
            "aliases": [],
            "user_input": "목이 길어?",
            "request_id": "request-1",
            "user_id": 1,
            "game_id": 1,
            "history": [{"question": "포유류야?", "answer": "YES"}],
        }

    @patch("app.services.messages.answer_turn")
    def test_success_returns_ai_result(self, mock_answer_turn):
        """AI 호출에 성공하면 결과를 그대로 반환한다."""
        mock_answer_turn.return_value = {
            "intent": "question", "reply": "YES", "is_correct": False,
        }
        result = call_ai_for_message(**self.arguments)
        self.assertEqual(result["reply"], "YES")
        mock_answer_turn.assert_called_once_with(**self.arguments)

    @patch("app.services.messages.answer_turn")
    def test_timeout_returns_504(self, mock_answer_turn):
        """AI 시간 초과를 504 AI_TIMEOUT으로 변환한다."""
        mock_answer_turn.side_effect = AITimeoutError("시간 초과")
        with self.assertRaises(AppError) as error:
            call_ai_for_message(**self.arguments)
        self.assertEqual(error.exception.status_code, 504)
        self.assertEqual(error.exception.code, "AI_TIMEOUT")

    @patch("app.services.messages.answer_turn")
    def test_ai_error_returns_502(self, mock_answer_turn):
        """AI 호출 실패를 502 AI_ERROR로 변환한다."""
        mock_answer_turn.side_effect = AIError("호출 실패")
        with self.assertRaises(AppError) as error:
            call_ai_for_message(**self.arguments)
        self.assertEqual(error.exception.status_code, 502)
        self.assertEqual(error.exception.code, "AI_ERROR")
