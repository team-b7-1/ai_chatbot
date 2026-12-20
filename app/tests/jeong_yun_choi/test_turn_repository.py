import unittest

from sqlmodel import Session, SQLModel, create_engine

from app.models import Category, Game, User, Word
from app.repositories.games import reserve_game_turn


class TurnRepositoryTests(unittest.TestCase):
    def setUp(self):
        """19회 사용한 게임을 테스트 DB에 준비한다."""
        self.engine = create_engine("sqlite://")
        SQLModel.metadata.create_all(self.engine)
        self.session = Session(self.engine)

        user = User(email="turn@example.com", password_hash="test", nickname="테스트")
        category = Category(code="animal", name="동물", description="동물")
        self.session.add_all([user, category])
        self.session.flush()
        word = Word(category_id=category.id, word="기린", level="쉬움")
        self.session.add(word)
        self.session.flush()
        game = Game(user_id=user.id, category_id=category.id, word_id=word.id, used_count=19)
        self.session.add(game)
        self.session.commit()
        self.game_id = game.id

    def tearDown(self):
        """테스트 DB 연결을 정리한다."""
        self.session.close()
        self.engine.dispose()

    def test_limit_is_not_exceeded(self):
        """20회까지 허용하고 21번째 증가는 막는다."""
        self.assertEqual(reserve_game_turn(self.session, self.game_id), 20)
        self.assertIsNone(reserve_game_turn(self.session, self.game_id))

    def test_rollback_restores_count(self):
        """저장 취소 시 증가한 횟수도 되돌린다."""
        self.assertEqual(reserve_game_turn(self.session, self.game_id), 20)
        self.session.rollback()
        game = self.session.get(Game, self.game_id)
        self.assertEqual(game.used_count, 19)
