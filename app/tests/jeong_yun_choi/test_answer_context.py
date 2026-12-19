import unittest
from unittest.mock import patch

from app.errors import AppError
from app.models import Category, Game, Word
from app.services.messages import load_answer_context


class AnswerContextTests(unittest.TestCase):
    def setUp(self):
        """테스트용 게임과 단어 데이터를 준비한다."""
        self.game = Game(id=1, user_id=1, category_id=2, word_id=3)
        self.category = Category(id=2, code="animal", name="동물", description="동물")
        self.word = Word(id=3, category_id=2, word="기린", aliases='["긴목동물"]', level="쉬움")

    @patch("app.services.messages.get_word_by_id")
    @patch("app.services.messages.get_category_by_id")
    def test_loads_category_answer_and_aliases(self, get_category, get_word):
        """게임의 주제·정답·동의어를 AI 입력 형식으로 준비한다."""
        get_category.return_value = self.category
        get_word.return_value = self.word
        result = load_answer_context(None, self.game)
        self.assertEqual(result, ("동물", "기린", ["긴목동물"]))

    @patch("app.services.messages.get_word_by_id")
    @patch("app.services.messages.get_category_by_id")
    def test_invalid_aliases_returns_server_error(self, get_category, get_word):
        """동의어 데이터가 잘못되면 서버 오류로 처리한다."""
        get_category.return_value = self.category
        self.word.aliases = "잘못된 JSON"
        get_word.return_value = self.word
        with self.assertRaises(AppError) as error:
            load_answer_context(None, self.game)
        self.assertEqual(error.exception.status_code, 500)
        self.assertEqual(error.exception.code, "INTERNAL_ERROR")
