from sqlalchemy import func
from sqlmodel import Session, select

from app.models import Category, Game, User, Word


# API 명세 5장 11번 : 사용자 목록
def count_users(session: Session) -> int:
    """전체 사용자 수를 센다."""
    return session.exec(select(func.count()).select_from(User)).one()


def find_users_with_game_count(session: Session, limit: int, offset: int):
    """사용자와 그 사용자의 게임 수를 최근 가입한 순으로 찾는다. 결과: [(User, 게임 수), ...]"""
    statement = (
        select(User, func.count(Game.id))
        .join(Game, Game.user_id == User.id, isouter=True)  # 게임이 없는 사용자도 0으로 나오게
        .group_by(User.id)
        .order_by(User.created_at.desc(), User.id.desc())
        .offset(offset)
        .limit(limit)
    )
    return session.exec(statement).all()


# API 명세 5장 12번 : 전체 게임 기록
def _game_filters(user_id: int | None, status: str | None) -> list:
    """값이 있는 조건만 모은다. 예: user_id만 주면 [Game.user_id == 3]"""
    filters = []
    if user_id is not None:
        filters.append(Game.user_id == user_id)
    if status is not None:
        filters.append(Game.status == status)
    return filters


def count_games(session: Session, user_id: int | None, status: str | None) -> int:
    """조건에 맞는 게임 수를 센다."""
    statement = select(func.count()).select_from(Game).where(*_game_filters(user_id, status))
    return session.exec(statement).one()


def find_games(session: Session, user_id: int | None, status: str | None, limit: int, offset: int):
    """조건에 맞는 게임을 최근 시작한 순으로 찾는다. 결과: [(Game, Category, Word, User), ...]"""
    statement = (
        select(Game, Category, Word, User)
        .join(Category, Game.category_id == Category.id)
        .join(Word, Game.word_id == Word.id)
        .join(User, Game.user_id == User.id)
        .where(*_game_filters(user_id, status))
        .order_by(Game.started_at.desc(), Game.id.desc())
        .offset(offset)
        .limit(limit)
    )
    return session.exec(statement).all()




# API 명세 5장 13번 : 게임 대화 내용
def find_game(session: Session, game_id: int):
    """게임 하나를 카테고리·정답 단어·사용자와 함께 찾는다. 없으면 None. 결과: (Game, Category, Word, User)"""
    statement = (
        select(Game, Category, Word, User)
        .join(Category, Game.category_id == Category.id)
        .join(Word, Game.word_id == Word.id)
        .join(User, Game.user_id == User.id)
        .where(Game.id == game_id)
    )
    return session.exec(statement).first()