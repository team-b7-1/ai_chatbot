from sqlmodel import Session, select
from sqlalchemy import func, update
from app.models import Game, Word


def list_user_games(session, user_id, status, limit, offset):
    """본인의 게임을 조건에 맞춰 최근 시작 순으로 조회한다."""
    # 로그인한 사용자의 게임만 조회한다.
    conditions = [Game.user_id == user_id]
    # 상태가 선택된 경우 해당 상태를 조회 조건에 추가한다.
    if status is not None:
        conditions.append(Game.status == status)
    # 페이지를 나누기 전 조건에 맞는 전체 게임 수를 센다.
    total = session.exec(
        select(func.count()).select_from(Game).where(*conditions)
    ).one()
    # 최근 게임부터 정렬하고 요청한 페이지의 게임만 가져온다.
    games = session.exec(
        select(Game).where(*conditions)
        .order_by(Game.started_at.desc(), Game.id.desc())
        .offset(offset).limit(limit)
    ).all()
    return total, games


def count_user_game_statuses(session, user_id):
    """본인 게임을 상태별로 세어 반환한다."""
    return session.exec(
        select(Game.status, func.count(Game.id))
        .where(Game.user_id == user_id)
        .group_by(Game.status)
    ).all()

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
