import unittest

from sqlmodel import Session, SQLModel, create_engine

from app.models import Category, Game, GameMessage, User, Word
from app.repositories.messages import get_message_by_key

class MessageRepositoryTests(unittest.TestCase):
    def test_find_saved_message_by_key(self):
        """같은 게임과 요청 키로 저장된 문답을 찾는다."""
        engine = create_engine("sqlite://")
        SQLModel.metadata.create_all(engine)

        with Session(engine) as session:
            # 문답이 속할 사용자와 카테고리를 준비한다.
            user = User(
                email = "owner@example.com",
                password_hash="test-hash",
                nickname="게임 주인",
            )
            category = Category(
                code="animal",
                name="동물",
                description="동물 실습",
            )
            session.add_all([user, category])
            session.flush()

            # 게임에 연결할 정답 단어를 준비한다.
            word = Word(
                category_id=category.id,
                word="기린",
                level="쉬움",
            )
            session.add(word)
            session.flush()

            # 사용자·카테고리·단어가 연결된 게임을 만든다.
            game = Game(
                user_id=user.id,
                category_id=category.id,
                word_id=word.id,
            )
            session.add(game)
            session.flush()

            # 이 게임에서 처리한 요청과 문답을 저장한다.
            message = GameMessage(
                game_id=game.id,
                seq=1,
                content="목이 길어?",
                kind="question",
                reply="YES",
                idempotency_key="request-abc",
                request_id="practice-1",
            )
            session.add(message)
            session.commit()

            # 같은 게임과 요청 키로 문답을 다시 찾는다.
            found_message = get_message_by_key(
                session,
                game_id=game.id,
                idempotency_key="request-abc",
            )

            self.assertEqual(found_message.id, message.id)

            # 같은 사용자의 다른 게임을 만든다.
            other_game = Game(
                user_id=user.id,
                category_id=category.id,
                word_id=word.id,
            )
            session.add(other_game)
            session.flush()

            # 다른 게임에서 같은 요청 키로 문답을 저장한다.
            other_message = GameMessage(
                game_id=other_game.id,
                seq=1,
                content="날 수 있어?",
                kind="question",
                reply="NO",
                idempotency_key="request-abc",
                request_id="practice-2",
            )
            session.add(other_message)
            session.commit()

            # 다른 게임 번호로 찾으면 그 게임의 문답이 나와야 한다.
            found_other_message = get_message_by_key(
                session,
                game_id=other_game.id,
                idempotency_key="request-abc",
            )

            self.assertEqual(found_other_message.id, other_message.id)
            self.assertEqual(found_other_message.content, "날 수 있어?")
            self.assertEqual(found_message.content, "목이 길어?")

        engine.dispose()