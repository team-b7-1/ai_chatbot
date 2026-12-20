import unittest

from sqlmodel import Session, SQLModel, create_engine

from app.models import Category, Word
from app.repositories.words import get_word_by_id


class WordRepositoryTests(unittest.TestCase):
    def test_find_word_by_id_even_if_inactive(self):
        """사용 중지된 단어도 번호로 조회한다."""
        engine = create_engine("sqlite://")
        SQLModel.metadata.create_all(engine)

        with Session(engine) as session:
            # 테스트용 카테고리를 준비한다.
            category = Category(
                code="animal",
                name="동물",
                description="동물 실습",
            )
            session.add(category)
            session.flush()

            # 기존 게임의 정답이 사용 중지된 상황을 준비한다.
            word = Word(
                category_id=category.id,
                word="기린",
                level="쉬움",
                is_active=False,
            )
            session.add(word)
            session.commit()

            # 단어 번호로 조회한다.
            found_word = get_word_by_id(session, word_id=word.id)

            self.assertIsNotNone(found_word)
            self.assertEqual(found_word.word, "기린")

        engine.dispose()
