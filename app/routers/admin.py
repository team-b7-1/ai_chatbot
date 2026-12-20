from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, field_serializer
from sqlmodel import Session

from app.db import get_session
from app.deps import get_current_admin
from app.services.admin import get_game_detail, list_ai_logs, list_games, list_users

# API 명세 5장 : 관리자 API. 모든 API가 관리자만 쓸 수 있다 (로그인 안 하면 401, 일반 계정이면 403).
router = APIRouter(prefix="/api/admin", tags=["관리자"], dependencies=[Depends(get_current_admin)])

GameStatus = Literal["in_progress", "success", "failed", "given_up"]  # API 명세 4장 게임 상태 값
AiCallStatus = Literal["success", "timeout", "error"]  # AI 호출 로그의 status 값


def to_utc(value: datetime | None) -> datetime | None:
    """SQLite는 시간대를 저장하지 않아서, 읽은 시각에 UTC를 다시 붙인다 (API 명세 1장: 시각은 ISO 8601)."""
    if value is None or value.tzinfo is not None:
        return value
    return value.replace(tzinfo=timezone.utc)


# ---------- 응답 모양 (응답 DTO) ----------
# DB 모델을 그대로 내보내지 않고, 명세에 있는 칸만 골라 보낸다. 비밀번호 해시는 절대 나가지 않는다.

class AdminUserItem(BaseModel):
    id: int
    email: str
    nickname: str
    role: str
    created_at: datetime
    game_count: int

    @field_serializer("created_at")
    def serialize_time(self, value: datetime) -> datetime:
        return to_utc(value)


class AdminUserPageResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[AdminUserItem]


class CategoryInfo(BaseModel):
    code: str
    name: str


class UserInfo(BaseModel):
    id: int
    nickname: str


class AdminGameItem(BaseModel):
    id: int
    category: CategoryInfo
    status: str
    used_count: int
    max_count: int
    answer: str  # 관리자는 진행 중인 게임의 정답도 본다 (API 명세 5장)
    started_at: datetime
    ended_at: datetime | None
    user: UserInfo

    @field_serializer("started_at", "ended_at")
    def serialize_time(self, value: datetime | None) -> datetime | None:
        return to_utc(value)


class AdminGamePageResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[AdminGameItem]


class AdminMessageItem(BaseModel):
    seq: int
    content: str
    kind: str
    reply: str
    reason: str | None  # AI 판단 근거. 로그에서 못 찾으면 null
    created_at: datetime

    @field_serializer("created_at")
    def serialize_time(self, value: datetime) -> datetime:
        return to_utc(value)


class AdminGameDetailResponse(BaseModel):
    id: int
    category: CategoryInfo
    status: str
    used_count: int
    max_count: int
    remaining_count: int
    answer: str  # 관리자는 진행 중인 게임의 정답도 본다 (API 명세 5장)
    started_at: datetime
    ended_at: datetime | None
    user: UserInfo
    messages: list[AdminMessageItem]

    @field_serializer("started_at", "ended_at")
    def serialize_time(self, value: datetime | None) -> datetime | None:
        return to_utc(value)


class AdminAiLogItem(BaseModel):
    """AI 호출 로그 한 줄. 로그 파일의 14개 항목 그대로 (API 명세 5장 14번)."""

    created_at: str | None  # 로그에 적힌 한국 시각 그대로 (예: 2026-12-15T19:28:23+09:00)
    request_id: str | None
    user_id: int | None
    game_id: int | None
    model: str | None
    attempt: int | None
    status: str | None
    latency_ms: int | None
    error_code: str | None
    intent: str | None
    reply: str | None
    confidence: float | None
    reason: str | None  # 성공한 호출의 판단 근거
    detail: str | None  # 실패한 호출의 사유. 이 항목이 생기기 전의 로그에는 없어서 null


class AdminAiLogPageResponse(BaseModel):
    limit: int
    next_cursor: str | None  # 더 오래된 로그가 없으면 null
    items: list[AdminAiLogItem]


# ---------- API ----------

@router.get("/users", response_model=AdminUserPageResponse)
def read_users(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    session: Session = Depends(get_session),
):
    """11. 사용자 목록 (최근 가입한 순)"""
    total, rows = list_users(session, limit, offset)
    items = [
        AdminUserItem(
            id=user.id,
            email=user.email,
            nickname=user.nickname,
            role=user.role,
            created_at=user.created_at,
            game_count=game_count,
        )
        for user, game_count in rows
    ]
    return AdminUserPageResponse(total=total, limit=limit, offset=offset, items=items)


@router.get("/games", response_model=AdminGamePageResponse)
def read_games(
    user_id: int | None = Query(None),
    status: GameStatus | None = Query(None),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    session: Session = Depends(get_session),
):
    """12. 전체 게임 기록 (최근 시작한 순). user_id, status로 거를 수 있다."""
    total, rows = list_games(session, user_id, status, limit, offset)
    items = [
        AdminGameItem(
            id=game.id,
            category=CategoryInfo(code=category.code, name=category.name),
            status=game.status,
            used_count=game.used_count,
            max_count=game.max_count,
            answer=word.word,
            started_at=game.started_at,
            ended_at=game.ended_at,
            user=UserInfo(id=user.id, nickname=user.nickname),
        )
        for game, category, word, user in rows
    ]
    return AdminGamePageResponse(total=total, limit=limit, offset=offset, items=items)


@router.get("/games/{game_id}", response_model=AdminGameDetailResponse)
def read_game_detail(game_id: int, session: Session = Depends(get_session)):
    """13. 게임 대화 내용. 문답마다 AI 판단 근거(reason)가 붙는다."""
    game, category, word, user, messages = get_game_detail(session, game_id)
    return AdminGameDetailResponse(
        id=game.id,
        category=CategoryInfo(code=category.code, name=category.name),
        status=game.status,
        used_count=game.used_count,
        max_count=game.max_count,
        remaining_count=game.max_count - game.used_count,
        answer=word.word,
        started_at=game.started_at,
        ended_at=game.ended_at,
        user=UserInfo(id=user.id, nickname=user.nickname),
        messages=[
            AdminMessageItem(
                seq=message.seq,
                content=message.content,
                kind=message.kind,
                reply=message.reply,
                reason=reason,
                created_at=message.created_at,
            )
            for message, reason in messages
        ],
    )


@router.get("/logs", response_model=AdminAiLogPageResponse)
def read_ai_logs(
    user_id: int | None = Query(None),
    game_id: int | None = Query(None),
    status: AiCallStatus | None = Query(None),
    limit: int = Query(100, ge=1, le=100),
    before: str | None = Query(None),
):
    """14. AI 호출 로그 (최신순, 커서 방식). 더 보려면 응답의 next_cursor를 before로 보낸다."""
    page = list_ai_logs(user_id, game_id, status, limit, before)
    items = [AdminAiLogItem(**{field: log.get(field) for field in AdminAiLogItem.model_fields}) for log in page["items"]]
    return AdminAiLogPageResponse(limit=limit, next_cursor=page["next_cursor"], items=items)