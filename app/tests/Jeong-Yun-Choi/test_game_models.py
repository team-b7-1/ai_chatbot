import unittest

from sqlalchemy import event
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, SQLModel, create_engine, select

from app.models import Category, Game, GameMessage, User, Word


class GameModelTests(unittest.TestCase):
    # 각 테스트에 외래 키를 검사하는 독립된 임시 DB를 준비한다.
    def setUp(self):
        self.engine = create_engine("sqlite://")

        # SQLite 연결마다 외래 키 검사 기능을 켠다.
        @event.listens_for(self.engine, "connect")
        def enable_foreign_keys(connection, connection_record):
            connection.execute("PRAGMA foreign_keys=ON")

        SQLModel.metadata.create_all(self.engine)

    # 테스트에 사용한 임시 DB 연결을 정리한다.
    def tearDown(self):
        self.engine.dispose()

    # 사용자·카테고리·단어와 게임·문답을 연결해 저장하고 조회한다.
    def test_save_game_and_message(self):
        with Session(self.engine) as session:
            user = User(email="test@example.com", password_hash="hash", nickname="테스트")
            category = Category(code="animal", name="동물", description="동물")
            session.add_all([user, category])
            session.flush()
            word = Word(category_id=category.id, word="기린", level="쉬움")
            session.add(word)
            session.flush()
            game = Game(user_id=user.id, category_id=category.id, word_id=word.id)
            session.add(game)
            session.flush()
            session.add(GameMessage(game_id=game.id, seq=1, content="동물이야?", kind="question", reply="YES", request_id="req-1"))
            session.commit()
            saved_game = session.exec(select(Game)).one()
            message = session.exec(select(GameMessage)).one()
            self.assertEqual(saved_game.word_id, word.id)
            self.assertEqual(saved_game.status, "in_progress")
            self.assertEqual(saved_game.used_count, 0)
            self.assertEqual(saved_game.max_count, 20)
            self.assertEqual(message.game_id, saved_game.id)

    # 같은 게임의 문답 순서가 중복되면 DB가 저장을 거절한다.
    def test_duplicate_sequence_is_rejected(self):
        with Session(self.engine) as session:
            user = User(email="test@example.com", password_hash="hash", nickname="테스트")
            category = Category(code="animal", name="동물", description="동물")
            session.add_all([user, category])
            session.flush()
            word = Word(category_id=category.id, word="기린", level="쉬움")
            session.add(word)
            session.flush()
            game = Game(user_id=user.id, category_id=category.id, word_id=word.id)
            session.add(game)
            session.flush()
            session.add_all([GameMessage(game_id=game.id, seq=1, content="질문", kind="question", reply="YES", request_id="a"), GameMessage(game_id=game.id, seq=1, content="질문", kind="question", reply="NO", request_id="b")])
            with self.assertRaises(IntegrityError):
                session.commit()


if __name__ == "__main__":
    unittest.main()
