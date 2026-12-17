from fastapi import FastAPI, HTTPException, Request, Depends
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware
from pydantic import BaseModel
from datetime import datetime, timezone
from pathlib import Path
import os
import secrets
from dotenv import load_dotenv
from .game import router as legacy_game_router
from .team_game import router as team_game_router
from .team_store import auth as team_auth, install_errors

load_dotenv(Path(__file__).resolve().parent.parent / '.env')

app = FastAPI()

# An ephemeral key supports local runs without a configured deployment secret.
app.add_middleware(
    SessionMiddleware,
    secret_key=os.getenv("SESSION_SECRET") or secrets.token_urlsafe(48),
    https_only=os.getenv("SESSION_HTTPS_ONLY") == "1",
)
if os.getenv("LOCAL_GAME_API", "").lower() == "true":
    app.include_router(legacy_game_router)
else:
    install_errors(app)
    app.include_router(team_auth)
    app.include_router(team_game_router)

# Legacy chat demo data. The game API uses SQLite independently.
users_db = {}
chat_logs = {}

def seed_users():
    for prefix in ('ADMIN', 'USER'):
        user_id = os.getenv(f'{prefix}_ID')
        password = os.getenv(f'{prefix}_PASSWORD')
        if not user_id or not password:
            continue
        if user_id in users_db:
            raise RuntimeError('ADMIN_ID and USER_ID must be different')
        users_db[user_id] = {
            'password': password,
            'email': os.getenv(f'{prefix}_EMAIL', ''),
            'nickname': os.getenv(f'{prefix}_NICKNAME', user_id),
            'is_admin': prefix == 'ADMIN',
            'created_at': datetime.now(timezone.utc).isoformat(),
        }
        chat_logs[user_id] = []

seed_users()


class SignupRequest(BaseModel):
    id: str
    password: str
    email: str
    nickname: str


class LoginRequest(BaseModel):
    id: str
    password: str


class ChatRequest(BaseModel):
    message: str


class ChatResponse(BaseModel):
    answer: str


class ChatEntry(BaseModel):
    question: str
    answer: str
    created_at: str


class ChatsResponse(BaseModel):
    chats: list[ChatEntry]


def get_current_user(request: Request) -> str:
    # 세션에서 user_id 가져오기, 없으면 401
    user_id = request.session.get("user_id")
    if not user_id or user_id not in users_db:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return user_id

def require_admin(user_id: str = Depends(get_current_user)) -> str:
    if not users_db[user_id].get('is_admin', False):
        raise HTTPException(status_code=403, detail='관리자 권한이 필요합니다')
    return user_id


@app.get("/api/health")
def health_check():
    return {"status": "ok"}


@app.post("/api/signup", status_code=201)
def signup(req: SignupRequest):
    if req.id in users_db:
        raise HTTPException(status_code=409, detail="User already exists")

    # 메모리에만 저장 (재시작시 소실)
    users_db[req.id] = {
        "password": req.password,
        "email": req.email,
        "nickname": req.nickname,
        "is_admin": False,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    chat_logs[req.id] = []

    return {"message": "User created"}


@app.post("/api/login")
def login(req: LoginRequest, request: Request):
    user = users_db.get(req.id)
    if not user or user["password"] != req.password:
        raise HTTPException(status_code=401, detail="Invalid credentials")

    # 세션에 user_id 저장
    request.session["user_id"] = req.id
    return {"message": "Logged in", "is_admin": user.get('is_admin', False)}


@app.post("/api/logout")
def logout(request: Request):
    request.session.clear()
    return {"message": "Logged out"}


@app.get("/api/me")
def get_me(user_id: str = Depends(get_current_user)):
    user = users_db[user_id]
    return {
        "id": user_id,
        "email": user["email"],
        "nickname": user["nickname"],
        "is_admin": user.get('is_admin', False),
    }


@app.post("/api/chat")
def post_chat(req: ChatRequest, user_id: str = Depends(get_current_user)) -> ChatResponse:
    if not req.message or not req.message.strip():
        raise HTTPException(status_code=400, detail="Message cannot be empty")

    # 결정적인 가짜 응답 (AI 연결 없음)
    fake_response = f"Echo: {req.message.strip()}"

    # 사용자 채팅 로그에 저장
    chat_logs[user_id].append({
        "question": req.message.strip(),
        "answer": fake_response,
        "created_at": datetime.now(timezone.utc).isoformat(),
    })

    return ChatResponse(answer=fake_response)


@app.get("/api/me/chats")
def get_chats(user_id: str = Depends(get_current_user)) -> ChatsResponse:
    chats = [
        ChatEntry(
            question=entry["question"],
            answer=entry["answer"],
            created_at=entry["created_at"],
        )
        for entry in chat_logs[user_id]
    ]
    return ChatsResponse(chats=chats)

@app.get('/api/admin/members')
def admin_members(_admin: str = Depends(require_admin)):
    return {'members': [{'id': uid, 'nickname': user['nickname'], 'email': user['email'], 'created_at': user['created_at']} for uid, user in users_db.items()]}

@app.get('/api/admin/chats')
def admin_chats(_admin: str = Depends(require_admin)):
    return {'chats': {uid: list(entries) for uid, entries in chat_logs.items()}}


# Flutter 빌드 디렉토리가 존재할 때만 정적 파일 서빙
flutter_build_path = Path(__file__).parent.parent / "build" / "web"
if flutter_build_path.exists():
    app.mount("/", StaticFiles(directory=str(flutter_build_path), html=True), name="static")
