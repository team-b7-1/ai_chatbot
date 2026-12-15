from datetime import datetime, timedelta, timezone

import jwt
from pwdlib import PasswordHash

from app.config import ACCESS_TOKEN_EXPIRE_SECONDS, JWT_SECRET_KEY

# 비밀번호 해시 도구. 권장 설정(Argon2)을 쓴다 (FastAPI 공식 튜토리얼과 같음)
password_hash = PasswordHash.recommended()

# JWT 서명 방식. 비밀키 하나로 서명하고 확인한다
JWT_ALGORITHM = "HS256"


def hash_password(password: str) -> str:
    """비밀번호 원문을 되돌릴 수 없는 해시로 바꾼다. DB에는 이 값만 저장한다."""
    return password_hash.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    """입력한 비밀번호가 저장된 해시와 맞는지 확인한다."""
    return password_hash.verify(password, hashed)


def create_access_token(user_id: int) -> str:
    """로그인 토큰을 만든다. 안에는 회원 번호(sub)와 만료 시각(exp)만 넣는다."""
    expire = datetime.now(timezone.utc) + timedelta(seconds=ACCESS_TOKEN_EXPIRE_SECONDS)
    payload = {"sub": str(user_id), "exp": expire}
    return jwt.encode(payload, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)


def decode_access_token(token: str) -> int | None:
    """토큰을 확인해 회원 번호를 돌려준다. 만료·위조·형식 오류면 None."""
    try:
        payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
        return int(payload["sub"])
    except (jwt.InvalidTokenError, KeyError, ValueError):
        return None