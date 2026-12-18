from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.db import get_session
from app.deps import get_current_user
from app.errors import AppError
from app.models import User
from app.security import create_access_token, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["인증"])

# 입력 규칙 (CM71-55)
EMAIL_PATTERN = r"^[A-Za-z0-9._+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+$"
PASSWORD_PATTERN = r"^[!-~]+$"  # 키보드로 입력하는 영문 문자 전부. 공백·한글 불가
NICKNAME_PATTERN = r"^[가-힣A-Za-z0-9]+$"  # 한글·영문·숫자. 공백·특수문자 불가


# ---------- 요청·응답 모양 (API 명세 3장) ----------

class SignupRequest(BaseModel):
    email: str = Field(max_length=100, pattern=EMAIL_PATTERN)
    password: str = Field(min_length=8, max_length=64, pattern=PASSWORD_PATTERN)
    nickname: str = Field(min_length=2, max_length=12, pattern=NICKNAME_PATTERN)

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value):
        # 앞뒤 공백을 지우고 소문자로 (User@a.com과 user@a.com은 같은 계정)
        return value.strip().lower() if isinstance(value, str) else value


class LoginRequest(BaseModel):
    email: str
    password: str


class UserOut(BaseModel):
    id: int
    email: str
    nickname: str
    role: str


class SignupResponse(UserOut):
    created_at: datetime


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# ---------- API ----------

@router.post("/signup", status_code=201, response_model=SignupResponse)
def signup(body: SignupRequest, session: Session = Depends(get_session)):
    """1. 회원가입. 같은 이메일이면 409 EMAIL_TAKEN"""
    if session.exec(select(User).where(User.email == body.email)).first():
        raise AppError(409, "EMAIL_TAKEN", "이미 가입된 이메일입니다.")

    user = User(
        email=body.email,
        password_hash=hash_password(body.password),
        nickname=body.nickname,
        role="user",  # 가입은 항상 일반 사용자
    )
    session.add(user)
    try:
        session.commit()
    except IntegrityError:
        # 거의 동시에 같은 이메일로 두 번 가입하면 DB의 unique 제약이 막는다
        session.rollback()
        raise AppError(409, "EMAIL_TAKEN", "이미 가입된 이메일입니다.")
    session.refresh(user)
    return user


@router.post("/login", response_model=LoginResponse)
def login(body: LoginRequest, session: Session = Depends(get_session)):
    """2. 로그인. 이메일이 없을 때와 비밀번호가 틀릴 때 같은 401 INVALID_CREDENTIALS"""
    email = body.email.strip().lower()
    user = session.exec(select(User).where(User.email == email)).first()
    if user is None or not verify_password(body.password, user.password_hash):
        raise AppError(401, "INVALID_CREDENTIALS", "이메일 또는 비밀번호가 올바르지 않습니다.")

    return LoginResponse(access_token=create_access_token(user.id), user=UserOut.model_validate(user, from_attributes=True))


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    """3. 내 정보. 토큰이 없거나 만료되면 401 UNAUTHORIZED"""
    return user