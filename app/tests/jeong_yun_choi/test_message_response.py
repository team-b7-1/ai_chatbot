import unittest

from app.models import Game, GameMessage
from app.services.messages import build_message_response


class MessageResponseTests(unittest.TestCase):
    def setUp(self):
        """테스트에 사용할 게임과 저장된 문답을 준비한다."""
        self.game = Game(
            id=1,
            user_id=1,
            category_id=1,
            word_id=1,
            status="in_progress",
            used_count=1,
            max_count=20,
        )
        self.message = GameMessage(
            id=1,
            game_id=1,
            seq=1,
            content="목이 길어?",
            kind="question",
            reply="YES",
            request_id="practice-1",
        )

    def test_answer_is_hidden_while_game_is_in_progress(self):
        """진행 중인 게임의 응답에는 정답을 공개하지 않는다."""
        response = build_message_response(
            game=self.game,
            message=self.message,
            answer="기린",
        )

        self.assertIsNone(response["game"]["answer"])
        self.assertEqual(response["message"]["seq"], 1)

    def test_answer_is_shown_when_game_has_ended(self):
        """끝난 게임의 응답에는 정답을 포함한다."""
        self.game.status = "success"

        response = build_message_response(
            game=self.game,
            message=self.message,
            answer="기린",
        )

        self.assertEqual(response["game"]["answer"], "기린")