from datetime import datetime, timezone
from app.errors import AppError
from sqlmodel import Session
from app.models import Category
from app.models.game import Game
from app.repositories.categories import get_category_by_code
from app.repositories.games import get_random_word, save_game, get_user_game, mark_game_given_up
from app.repositories.messages import get_game_messages
from app.repositories.words import get_word_by_id


def give_up_game(session: Session, game_id: int, user_id: int) -> dict:
    """게임을 포기하고 종료 결과와 정답을 반환한다."""
    game = get_user_game(session, game_id, user_id)
    if game is None:
        raise AppError(404, "NOT_FOUND", "게임을 찾을 수 없습니다.")
    word = get_word_by_id(session, game.word_id)
    if word is None:
        raise AppError(500, "INTERNAL_ERROR", "서버 데이터에 문제가 있습니다.")

    updated_id = mark_game_given_up(
        session, game_id, user_id, datetime.now(timezone.utc)
    )
    if updated_id is None:
        session.rollback()
        raise AppError(409, "GAME_ENDED", "이미 끝난 게임입니다.")

    session.expire_all()
    game = session.get(Game, updated_id)
    result = {
        "id": game.id,
        "status": game.status,
        "used_count": game.used_count,
        "max_count": game.max_count,
        "remaining_count": game.max_count - game.used_count,
        "answer": word.word,
        "ended_at": game.ended_at,
    }
    session.commit()
    return result


def get_game_detail(session: Session, game_id: int, user_id: int) -> dict:
    """본인 게임과 문답을 조회하고 정답 공개 여부를 결정한다."""
    game = get_user_game(session, game_id, user_id)
    if game is None:
        raise AppError(404, "NOT_FOUND", "게임을 찾을 수 없습니다.")
    category = session.get(Category, game.category_id)
    word = get_word_by_id(session, game.word_id)
    if category is None or word is None:
        raise AppError(500, "INTERNAL_ERROR", "서버 데이터에 문제가 있습니다.")
    messages = get_game_messages(session, game_id)
    return {
        "id": game.id,
        "category": {"code": category.code, "name": category.name},
        "status": game.status,
        "used_count": game.used_count,
        "max_count": game.max_count,
        "remaining_count": game.max_count - game.used_count,
        "answer": None if game.status == "in_progress" else word.word,
        "started_at": game.started_at,
        "ended_at": game.ended_at,
        "messages": [
            {"seq": m.seq, "content": m.content, "kind": m.kind,
             "reply": m.reply, "created_at": m.created_at}
            for m in messages
        ],
    }

def start_game(session, user_id, category_code):
    """카테고리를 확인하고 게임을 저장한다."""
    category = get_category_by_code(session, category_code)     # 예 : "animal"

    # API 명세 4장 5번 : 유효한 카테고리가 DB에 없으면 서버 데이터 오류
    if category is None:
        raise AppError(500, "INTERNAL_ERROR", "서버 데이터에 문제가 있습니다.")
    word = get_random_word(session, category.id)    # 예 : 1번 카테고리의 단어
    if word is None:
        raise AppError(500, "INTERNAL_ERROR", "서버 데이터에 문제가 있습니다.")
    game = Game(
        user_id = user_id,
        category_id = category.id,
        word_id = word.id,
    )
    saved_game = save_game(session, game)    # 저장된 게임
    return saved_game, category
