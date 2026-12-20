# 모든 모델을 여기서 불러와야 create_db_and_tables()가 테이블을 만든다.
from app.models.user import User
from app.models.word import Category, Word
from app.models.game import Game, GameMessage

__all__ = ["User", "Category", "Word", "Game", "GameMessage"]
