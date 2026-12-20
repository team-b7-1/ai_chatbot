import unittest
from unittest.mock import patch

from sqlmodel import Session, SQLModel, create_engine

from app.errors import AppError
from app.services.messages import get_playable_game
from app.models import Category, Game, User, Word


class GameAccessTests(unittest.TestCase):
    def test_missing_game_returns_404(self):
        """존재하지 않는 게임은 404 오류로 처리한다."""
        engine = create_engine("sqlite://")
        SQLModel.metadata.create_all(engine)

        with Session(engine) as session:
            with self.assertRaises(AppError) as error:
                get_playable_game(session, game_id = 1, user_id = 1)

        self.assertEqual(error.exception.status_code, 404)
        self.assertEqual(error.exception.code, "NOT_FOUND")
        engine.dispose()

    def test_other_users_game_returns_404(self):
        """다른 사용자의 게임은 404 오류로 처리한다."""
        engine = create_engine("sqlite://")
        SQLModel.metadata.create_all(engine)

        with Session(engine) as session:
            # 서로 다른 두 사용자와 카테고리를 준비한다.
            owner = User(
                email = "owner@example.com",
                password_hash = "test-hash",
                nickname = "게임 주인",
            )
            other_user = User(
                email = "other@example.com",
                password_hash = "test-hash",
                nickname = "다른 사용자",
            )
            category = Category(
                code = "animal",
                name = "동물",
                description = "동물 실습",
            )
            session.add_all([owner, other_user, category])
            session.flush()

            # 카테고리의 단어와 주인의 게임을 만든다.
            word = Word(
                category_id = category.id,
                word = "기린",
                level = "쉬움",
            )
            session.add(word)
            session.flush()

            game = Game(
                user_id = owner.id,
                category_id = category.id,
                word_id = word.id,
            )
            session.add(game)
            session.commit()

            # 다른 사용자가 주인의 게임에 접근한다.
            with self.assertRaises(AppError) as error:
                get_playable_game(
                    session,
                    game_id = game.id,
                    user_id = other_user.id,
                )

        self.assertEqual(error.exception.status_code, 404)
        self.assertEqual(error.exception.code, "NOT_FOUND")
        engine.dispose()

    @patch("app.services.messages.get_user_game")
    def test_ended_game_returns_409(self, mock_get_user_game):
        """이미 끝난 게임은 409 오류로 처리한다."""
        # DB 조회 결과가 종료된 게임이라고 가정한다.
        mock_get_user_game.return_value = Game(
            id = 1,
            user_id = 1,
            category_id = 1,
            word_id = 1,
            status = "success",
        )

        with self.assertRaises(AppError) as error:
            get_playable_game(None, game_id = 1, user_id = 1)

        self.assertEqual(error.exception.status_code, 409)
        self.assertEqual(error.exception.code, "GAME_ENDED")

    def test_owner_can_access_in_progress_game(self):
        """사용자는 자신의 진행 중인 게임을 사용할 수 있다."""
        engine = create_engine("sqlite://")
        SQLModel.metadata.create_all(engine)

        with Session(engine) as session:
            # 테스트용 사용자와 카테고리를 만든다.
            user = User(
                email = "owner@example.com",
                password_hash = "test-hash",
                nickname = "게임 주인",
            )
            category = Category(
                code = "animal",
                name = "동물",
                description = "동물 실습",
            )
            session.add_all([user, category])
            session.flush()

            # 카테고리에 정답 단어를 연결한다.
            word = Word(
                category_id = category.id,
                word = "기린",
                level = "쉬움",
            )
            session.add(word)
            session.flush()

            # 사용자의 진행 중인 게임을 저장한다.
            game = Game(
                user_id = user.id,
                category_id = category.id,
                word_id = word.id,
                status = "in_progress",
            )
            session.add(game)
            session.commit()

            # 게임 주인이 자신의 게임을 요청한다.
            found_game = get_playable_game(
                session,
                game_id = game.id,
                user_id = user.id,
            )

            self.assertEqual(found_game.id, game.id)
            self.assertEqual(found_game.status, "in_progress")

        engine.dispose()
