from fastapi import APIRouter, Depends
from sqlmodel import Session
from app.db import get_session
from app.deps import get_current_user
from app.models import User
from app.services.games import get_game_stats

router = APIRouter(prefix="/api/me", tags=["내 정보"])


@router.get("/stats")
def read_stats(
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    """로그인한 사용자의 게임 전적을 조회한다."""
    return get_game_stats(session, user.id)
