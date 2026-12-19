from sqlmodel import Session, select
from sqlalchemy import func, update
from app.models import Game, Word

def mark_game_given_up(session: Session, game_id: int, user_id: int, ended_at):
    """본인의 진행 중인 게임만 포기 상태로 변경한다."""
    statement = (
        update(Game)
        .where(
            Game.id == game_id,
            Game.user_id == user_id,
            Game.status == "in_progress",
        )
        .values(status="given_up", ended_at=ended_at)
        .returning(Game.id)
    )
    return session.exec(statement).scalar_one_or_none()


def save_game(session, game):
    """전달받은 게임을 DB에 저장할 수 있도록 세션에 추가한다."""
    session.add(game)
    session.commit()
    session.refresh(game)
    return game

def get_random_word(session: Session, category_id: int) -> Word | None:
    """선택한 카테고리에서 사용 중인 단어 하나를 무작위로 찾는다."""
    statement = (
        select(Word)
        .where(Word.category_id == category_id, Word.is_active == True)
        .order_by(func.random())
    )
    return session.exec(statement).first()

# API 명세 4장 6번 : 로그인한 사용자의 게임 조회
def get_user_game(session: Session, game_id: int, user_id: int) -> Game | None:
    """게임 번호와 사용자 번호가 모두 일치하는 게임을 찾는다."""
    statement = select(Game).where(
        Game.id == game_id,
        Game.user_id == user_id,
    )
    return session.exec(statement).first()


# API 명세 7장: 질문 횟수 조건부 갱신
def reserve_game_turn(session: Session, game_id: int) -> int | None:
    """진행 중이고 횟수가 남은 게임의 사용 횟수를 1 증가시킨다."""
    statement = (
        update(Game)
        .where(
            Game.id == game_id,
            Game.status == "in_progress",
            Game.used_count < Game.max_count,
        )
        .values(used_count=Game.used_count + 1)
        .returning(Game.used_count)
    )
    return session.exec(statement).scalar_one_or_none()
