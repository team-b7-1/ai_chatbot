from sqlmodel import Session

from app.errors import AppError
from app.llm.call_log import InvalidCursorError, read_ai_calls
from app.repositories.admin import count_games, count_users, find_game, find_games, find_users_with_game_count
from app.repositories.messages import get_game_messages


# API 명세 5장 11번
def list_users(session: Session, limit: int, offset: int):
    """사용자 목록 한 페이지와 전체 수를 돌려준다."""
    total = count_users(session)
    rows = find_users_with_game_count(session, limit, offset)
    return total, rows


# API 명세 5장 12번
def list_games(session: Session, user_id: int | None, status: str | None, limit: int, offset: int):
    """게임 기록 한 페이지와 전체 수를 돌려준다. 관리자는 진행 중인 게임의 정답도 본다."""
    total = count_games(session, user_id, status)
    rows = find_games(session, user_id, status, limit, offset)
    return total, rows


# API 명세 5장 13번
def get_game_detail(session: Session, game_id: int):
    """게임 하나와 그 문답을 돌려준다. 문답마다 AI 판단 근거(reason)를 붙인다. 없는 게임이면 404."""
    row = find_game(session, game_id)
    if row is None:
        raise AppError(404, "NOT_FOUND", "게임을 찾을 수 없습니다.")
    game, category, word, user = row
    messages = get_game_messages(session, game_id)

    # 판단 근거는 AI 호출 로그 파일에 있다. 문답과 같은 request_id로 짝을 짓는다.
    # 로그는 최신순이라, 같은 request_id가 여러 번이면(재시도) 가장 최근 것을 쓴다.
    logs = read_ai_calls(game_id=game_id, status="success", limit=None)["items"]
    reasons = {}
    for log in logs:
        reasons.setdefault(log.get("request_id"), log.get("reason"))

    return game, category, word, user, [(message, reasons.get(message.request_id)) for message in messages]


# API 명세 5장 14번
def list_ai_logs(user_id: int | None, game_id: int | None, status: str | None, limit: int, before: str | None):
    """AI 호출 로그를 최신순으로 limit개와 다음 커서를 돌려준다. 잘못된 커서면 400 INVALID_CURSOR."""
    try:
        return read_ai_calls(user_id=user_id, game_id=game_id, status=status, limit=limit, before=before)
    except InvalidCursorError:
        raise AppError(400, "INVALID_CURSOR", "before 값이 올바르지 않습니다.")