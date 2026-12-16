from datetime import datetime, timezone
from enum import Enum

from sqlmodel import Field, SQLModel


class UserRole(str, Enum):
    """회원 역할. 이름과 값을 같게 둬서 DB에도 "user", "admin"으로 저장된다."""

    user = "user"
    admin = "admin"


class User(SQLModel, table=True):
    """회원 (API 명세 7장 users)"""

    __tablename__ = "users"

    id: int | None = Field(default=None, primary_key=True)
    email: str = Field(max_length=100, unique=True, index=True)
    password_hash: str
    nickname: str = Field(max_length=12)
    role: UserRole = Field(default=UserRole.user)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))