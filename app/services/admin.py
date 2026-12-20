from sqlmodel import Session

from app.repositories.admin import count_games, count_users, find_games, find_users_with_game_count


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