import unittest

from sqlmodel import Session, SQLModel, create_engine

from app.models import GameMessage
from app.services.messages import load_message_history


class MessageHistoryTests(unittest.TestCase):
    def test_history_contains_only_current_game_in_order(self):
        """현재 게임의 이전 문답을 순서대로 변환한다."""
        engine = create_engine("sqlite://")
        SQLModel.metadata.create_all(engine)

        with Session(engine) as session:
            session.add_all([
                GameMessage(game_id=1, seq=2, content="물에 살아?",
                            kind="question", reply="NO", request_id="two"),
                GameMessage(game_id=2, seq=1, content="날 수 있어?",
                            kind="question", reply="YES", request_id="other"),
                GameMessage(game_id=1, seq=1, content="다리가 네 개야?",
                            kind="question", reply="YES", request_id="one"),
            ])
            session.commit()

            self.assertEqual(
                load_message_history(session, 1),
                [
                    {"question": "다리가 네 개야?", "answer": "YES"},
                    {"question": "물에 살아?", "answer": "NO"},
                ],
            )

        engine.dispose()

    def test_empty_history(self):
        """이전 문답이 없으면 빈 목록을 반환한다."""
        engine = create_engine("sqlite://")
        SQLModel.metadata.create_all(engine)

        with Session(engine) as session:
            self.assertEqual(load_message_history(session, 1), [])

        engine.dispose()
