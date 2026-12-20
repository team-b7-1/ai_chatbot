from datetime import datetime, timezone
from app.errors import AppError
from sqlmodel import Session
from app.models import Category
from app.models.game import Game
from app.repositories.categories import get_category_by_code
from app.repositories.games import get_random_word, save_game, get_user_game, mark_game_given_up
from app.repositories.games import list_user_games, count_user_game_statuses
from app.repositories.messages import get_game_messages
from app.repositories.words import get_word_by_id


def list_games(session, user_id, status, limit, offset):
    """본인 게임 목록과 페이지 정보를 구성한다."""
    total, games = list_user_games(session, user_id, status, limit, offset)
    items = []
    for game in games:
        category = session.get(Category, game.category_id)
        word = get_word_by_id(session, game.word_id)
        if category is None or word is None:
            raise AppError(500, "INTERNAL_ERROR", "서버 데이터에 문제가 있습니다.")
        items.append({
            "id": game.id,
            "category": {"code": category.code, "name": category.name},
            "status": game.status,
            "used_count": game.used_count,
            "max_count": game.max_count,
            "answer": None if game.status == "in_progress" else word.word,
            "started_at": game.started_at,
            "ended_at": game.ended_at,
        })
    return {"total": total, "limit": limit, "offset": offset, "items": items}


def get_game_stats(session, user_id):
    """본인 게임의 상태별 횟수와 성공률을 계산한다."""
    counts = dict(count_user_game_statuses(session, user_id))
    success = counts.get("success", 0)
    failed = counts.get("failed", 0)
    given_up = counts.get("given_up", 0)
    in_progress = counts.get("in_progress", 0)
    finished = success + failed + given_up
    return {
        "total": sum(counts.values()),
        "success": success,
        "failed": failed,
        "given_up": given_up,
        "in_progress": in_progress,
        "success_rate": round(success / finished, 2) if finished else 0,
    }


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
