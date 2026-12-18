"""게임과 게임 문답을 저장하는 모델."""

from datetime import datetime, timezone

from sqlmodel import Field, SQLModel, UniqueConstraint


class Game(SQLModel, table=True):
    """한 사용자가 진행하는 게임 한 판의 상태와 정답 연결을 저장한다."""

    __tablename__ = "games"

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id")
    category_id: int = Field(foreign_key="categories.id")
    word_id: int = Field(foreign_key="words.id")
    status: str = Field(default="in_progress")
    used_count: int = Field(default=0)
    max_count: int = Field(default=20)
    started_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    ended_at: datetime | None = Field(default=None)


class GameMessage(SQLModel, table=True):
    """게임 입력 한 번과 그에 대한 답변을 함께 저장한다."""

    __tablename__ = "game_messages"
    __table_args__ = (
        UniqueConstraint("game_id", "seq"),
        UniqueConstraint("game_id", "idempotency_key"),
    )

    id: int | None = Field(default=None, primary_key=True)
    game_id: int = Field(foreign_key="games.id")
    seq: int
    content: str
    kind: str
    reply: str
    idempotency_key: str | None = Field(default=None)
    request_id: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
