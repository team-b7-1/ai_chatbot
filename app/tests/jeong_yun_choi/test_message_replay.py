import unittest
from unittest.mock import patch

from app.models import Game, GameMessage
from app.services.messages import find_existing_message, prepare_message_request
from app.errors import AppError


class MessageReplayTests(unittest.TestCase):
    @patch("app.services.messages.get_message_by_key")
    def test_existing_message_is_returned(self, mock_get_message):
        """같은 요청으로 저장된 문답이 있으면 돌려준다."""
        saved_message = GameMessage(
            id=1,
            game_id=1,
            seq=1,
            content="목이 길어?",
            kind="question",
            reply="YES",
            idempotency_key="request-abc",
            request_id="practice-1",
        )
        mock_get_message.return_value = saved_message

        result = find_existing_message(
            session=None,
            game_id=1,
            idempotency_key="request-abc",
        )

        self.assertEqual(result.id, saved_message.id)
        mock_get_message.assert_called_once_with(
            None,
            game_id=1,
            idempotency_key="request-abc",
        )

    @patch("app.services.messages.get_message_by_key")
    def test_no_key_skips_lookup(self, mock_get_message):
        """요청 키가 없으면 기존 문답 조회를 건너뛴다."""
        result = find_existing_message(
            session=None,
            game_id=1,
            idempotency_key=None,
        )

        self.assertIsNone(result)
        mock_get_message.assert_not_called()


    @patch("app.services.messages.find_existing_message")
    @patch("app.services.messages.get_user_game")
    def test_replay_is_found_even_if_game_has_ended(
        self,
        mock_get_user_game,
        mock_find_existing_message,
    ):
        """게임이 끝났어도 처리된 요청이면 기존 문답을 찾는다."""
        game = Game(
            id=1,
            user_id=1,
            category_id=1,
            word_id=1,
            status="success",
        )
        saved_message = GameMessage(
            id=1,
            game_id=1,
            seq=1,
            content="기린이야?",
            kind="guess",
            reply="CORRECT",
            idempotency_key="request-abc",
            request_id="practice-1",
        )
        mock_get_user_game.return_value = game
        mock_find_existing_message.return_value = saved_message

        found_game, found_message = prepare_message_request(
            session=None,
            game_id=1,
            user_id=1,
            idempotency_key="request-abc",
        )

        self.assertIs(found_game, game)
        self.assertIs(found_message, saved_message)

    @patch("app.services.messages.find_existing_message")
    @patch("app.services.messages.get_user_game")
    def test_new_request_on_ended_game_returns_409(
        self,
        mock_get_user_game,
        mock_find_existing_message,
    ):
        """끝난 게임에 새로운 요청이 오면 409 오류로 처리한다."""
        # 게임은 끝났고, 같은 키로 처리한 문답은 없는 상황이다.
        mock_get_user_game.return_value = Game(
            id=1,
            user_id=1,
            category_id=1,
            word_id=1,
            status="success",
        )
        mock_find_existing_message.return_value = None

        with self.assertRaises(AppError) as error:
            prepare_message_request(
                session=None,
                game_id=1,
                user_id=1,
                idempotency_key="new-request",
            )

        self.assertEqual(error.exception.status_code, 409)
        self.assertEqual(error.exception.code, "GAME_ENDED")