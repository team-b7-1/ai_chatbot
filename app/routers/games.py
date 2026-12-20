from uuid import uuid4
from typing import Literal

from fastapi import APIRouter, Depends, Request, Query
from fastapi import Header
from pydantic import BaseModel, Field, field_validator

from app.deps import get_current_user
from app.models import User
from app.models.word import CategoryCode
from app.llm import call_log

from sqlmodel import Session
from app.db import get_session

from app.services.games import start_game as start_game_service
from app.services.games import get_game_detail, give_up_game
from app.services.games import list_games
from app.services.messages import (
    build_existing_message_response,
    prepare_message_request,
    process_new_message,
)


# API 명세 4장 : 게임 API의 공통 주소
router = APIRouter(prefix="/api/games", tags=["게임"])


@router.get("")
def read_games(
    # 조회할 게임 상태를 선택한다. 생략하면 전체 상태를 조회한다.
    status: Literal["in_progress", "success", "failed", "given_up"] | None = None,
    # 한 번에 가져올 게임 수와 건너뛸 게임 수를 정한다.
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    """로그인한 사용자의 게임 목록을 조회한다."""
    return list_games(session, user.id, status, limit, offset)


@router.post("/{game_id}/give-up")
def give_up(
    game_id: int,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    """로그인한 사용자의 진행 중인 게임을 포기한다."""
    return give_up_game(session, game_id, user.id)


@router.get("/{game_id}")
def read_game_detail(
    game_id: int,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    """로그인한 사용자의 게임과 문답을 조회한다."""
    return get_game_detail(session, game_id, user.id)

# API 명세 4장 5번 : 게임 시작 요청
class GameStartRequest(BaseModel):
    """게임을 시작할 때 선택한 카테고리 코드를 받는다."""

    category: CategoryCode   # 선택지 : "animal" | "food"


# API 명세 4장 6번 : 질문·정답 입력 요청
class GameMessageRequest(BaseModel):
    """사용자가 입력한 질문이나 정답 시도를 받는다."""

    content: str = Field(min_length=1, max_length=100)  # 예 : "동물이야?"

    @field_validator("content", mode="before")
    @classmethod
    def trim_content(cls, value):
        """입력 문자열의 앞뒤 공백을 제거한다."""
        return value.strip() if isinstance(value, str) else value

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

# API 명세 4장 6번: 질문·정답 입력
@router.post("/{game_id}/messages")
def send_message(
    game_id: int,
    request: GameMessageRequest,
    http_request: Request,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    """질문을 받아 본인 게임과 기존 요청을 확인한다."""
    # AI 로그와 같은 요청 번호로 질문 접수를 기록한다.
    request_id = getattr(http_request.state, "request_id", None) or str(uuid4())
    http_request.state.request_id = request_id
    call_log.log_event("request_received", request_id=request_id,
                       user_id=user.id, game_id=game_id)
    game, existing_message = prepare_message_request(
        session=session,
        game_id=game_id,
        user_id=user.id,
        idempotency_key=idempotency_key,
    )

    # 이미 처리된 요청은 기존 문답과 현재 게임 정보를 반환한다.
    if existing_message is not None:
        return build_existing_message_response(session, game, existing_message)

    return process_new_message(session, game, request.content, idempotency_key, request_id)
