from datetime import datetime, timezone

from sqlmodel import Field, SQLModel


class User(SQLModel, table=True):
    """회원 (API 명세 7장 users)"""

    __tablename__ = "users"

    id: int | None = Field(default=None, primary_key=True)
    email: str = Field(max_length=100, unique=True, index=True)
    password_hash: str
    nickname: str = Field(max_length=12)
    role: str = Field(default="user")  # "user" 또는 "admin"
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))