from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.deps import get_current_user
from app.models import User
from app.models.word import CategoryCode

from sqlmodel import Session
from app.db import get_session

from app.services.games import start_game as start_game_service


# API 명세 4장 : 게임 API의 공통 주소
router = APIRouter(prefix="/api/games", tags=["게임"])

# API 명세 4장 5번 : 게임 시작 요청
class GameStartRequest(BaseModel):
    """게임을 시작할 때 선택한 카테고리 코드를 받는다."""

    category: CategoryCode   # 선택지 : "animal" | "food"

# API 명세 4장 5번 : POST /api/games
@router.post("", status_code = 201)
def start_game(request: GameStartRequest,
               user: User = Depends(get_current_user),
               session: Session = Depends(get_session),):
    """로그인한 사용자의 게임 시작 요청을 받는다."""
    game, category = start_game_service(session, user.id, request.category)
    # API 명세 4장 5번 : 게임 시작 응답
    return {"id": game.id,
            "status": game.status,
            "used_count": game.used_count,  # 질문을 사용한 횟수
            "max_count": game.max_count,    # 질문할 수 있는 최대 횟수: 20회
            "remaining_count": game.max_count - game.used_count,    # 남은 질문 횟수
            "started_at": game.started_at,  # 게임 시작 시각
            "ended_at": game.ended_at,      # 게임 종료 시각
            "answer": None,                  # 게임 진행 중에는 정답을 공개하지 않음
            "category": {
                "code": category.code,      # 카테고리 코드 (예 : "animal")
                "name": category.name,      # 카테고리 이름 (예 : "동물")
                }
            }
