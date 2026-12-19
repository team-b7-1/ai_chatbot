import unittest

from pydantic import ValidationError

from app.routers.games import GameMessageRequest


class GameMessageInputTests(unittest.TestCase):
    def test_valid_content(self):
        """질문 앞뒤 공백을 제거한다."""
        request = GameMessageRequest(content="  동물이야?  ")
        self.assertEqual(request.content, "동물이야?")

    def test_blank_content(self):
        """공백만 있는 질문은 거절한다."""
        with self.assertRaises(ValidationError):
            GameMessageRequest(content="   ")

    def test_content_over_100_characters(self):
        """100자를 넘는 질문은 거절한다."""
        with self.assertRaises(ValidationError):
            GameMessageRequest(content="가" * 101)
