from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlmodel import Session

from app.db import get_session
from app.errors import AppError
from app.models import User
from app.security import decode_access_token

# 요청 헤더의 "Authorization: Bearer <토큰>"을 꺼낸다.
# auto_error=False: 토큰이 없을 때 FastAPI 기본 에러 대신 우리 에러(401 UNAUTHORIZED)를 보내기 위해
bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    session: Session = Depends(get_session),
) -> User:
    """로그인한 사용자를 돌려준다. 토큰이 없거나 만료·위조면 401. 다른 파트 API가 가져다 쓴다."""
    if credentials is None:
        raise AppError(401, "UNAUTHORIZED", "로그인이 필요합니다.")

    user_id = decode_access_token(credentials.credentials)
    user = session.get(User, user_id) if user_id is not None else None
    if user is None:
        raise AppError(401, "UNAUTHORIZED", "로그인이 필요합니다.")
    return user


def get_current_admin(user: User = Depends(get_current_user)) -> User:
    """관리자만 통과시킨다. 로그인 안 했으면 401, 일반 계정이면 403."""
    if user.role != "admin":
        raise AppError(403, "FORBIDDEN", "관리자만 사용할 수 있습니다.")
    return user