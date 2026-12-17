from __future__ import annotations

import base64
import contextlib
import datetime as dt
import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import threading
import urllib.parse
import uuid
from pathlib import Path
from typing import Any, Iterator

from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import OAuth2PasswordBearer

LIMIT = 20

auth = APIRouter(prefix="/api/auth", tags=["auth"])

_oauth2 = OAuth2PasswordBearer(tokenUrl="/api/auth/token", auto_error=False)
_db_lock = threading.Lock()
_seeded_paths: set[str] = set()


def now() -> str:
    return dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).isoformat()


def fail(status: int, code: str, message: str) -> None:
    raise HTTPException(status_code=status, detail={"code": code, "message": message})


def account(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": int(row["id"]),
        "email": row["email"],
        "nickname": row["nickname"],
        "role": row["role"],
        "created_at": row["created_at"],
    }


def _db_path() -> str:
    env_path = os.getenv("TEAM_GAME_DB_PATH")
    if env_path:
        return env_path
    return str(Path(__file__).resolve().with_name("team-games.sqlite3"))


def _request_id(request: Request | None) -> str:
    if request is None:
        return uuid.uuid4().hex
    rid = getattr(request.state, "request_id", None)
    if not rid:
        rid = uuid.uuid4().hex
        request.state.request_id = rid
    return rid


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


_PROCESS_JWT_SECRET = secrets.token_bytes(32)


def _jwt_secret() -> bytes:
    value = os.getenv("TEAM_JWT_SECRET") or os.getenv("SESSION_SECRET")
    return value.encode("utf-8") if value else _PROCESS_JWT_SECRET


def _jwt_encode(sub: int) -> str:
    header = {"alg": "HS256", "typ": "JWT"}
    exp = int(dt.datetime.now(dt.timezone.utc).timestamp()) + 24 * 3600
    payload = {"sub": str(sub), "exp": exp}
    encoded_header = _b64url_encode(json.dumps(header, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))
    encoded_payload = _b64url_encode(json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))
    signing_input = f"{encoded_header}.{encoded_payload}".encode("ascii")
    signature = hmac.new(_jwt_secret(), signing_input, hashlib.sha256).digest()
    return f"{encoded_header}.{encoded_payload}.{_b64url_encode(signature)}"


def _jwt_decode(token: str) -> dict[str, Any]:
    parts = token.split(".")
    if len(parts) != 3:
        fail(401, "UNAUTHORIZED", "인증이 필요합니다.")
    encoded_header, encoded_payload, encoded_sig = parts
    try:
        header = json.loads(_b64url_decode(encoded_header).decode("utf-8"))
        payload = json.loads(_b64url_decode(encoded_payload).decode("utf-8"))
        signature = _b64url_decode(encoded_sig)
    except Exception:
        fail(401, "UNAUTHORIZED", "인증이 필요합니다.")
    if header != {"alg": "HS256", "typ": "JWT"}:
        fail(401, "UNAUTHORIZED", "인증이 필요합니다.")
    signing_input = f"{encoded_header}.{encoded_payload}".encode("ascii")
    expected = hmac.new(_jwt_secret(), signing_input, hashlib.sha256).digest()
    if not hmac.compare_digest(signature, expected):
        fail(401, "UNAUTHORIZED", "인증이 필요합니다.")
    if not isinstance(payload, dict):
        fail(401, "UNAUTHORIZED", "인증이 필요합니다.")
    sub = payload.get("sub")
    exp = payload.get("exp")
    if not isinstance(sub, str) or not sub.isdigit() or not isinstance(exp, int):
        fail(401, "UNAUTHORIZED", "인증이 필요합니다.")
    if int(dt.datetime.now(dt.timezone.utc).timestamp()) >= exp:
        fail(401, "UNAUTHORIZED", "인증이 필요합니다.")
    return payload


def _hash_password(password: str, salt: bytes | None = None) -> str:
    if salt is None:
        salt = secrets.token_bytes(16)
    rounds = 120_000
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, rounds)
    return f"pbkdf2_sha256${rounds}${_b64url_encode(salt)}${_b64url_encode(digest)}"


def _verify_password(password: str, stored: str) -> bool:
    try:
        scheme, rounds_text, salt_text, digest_text = stored.split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        rounds = int(rounds_text)
        salt = _b64url_decode(salt_text)
        expected = _b64url_decode(digest_text)
    except Exception:
        return False
    actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, rounds)
    return hmac.compare_digest(actual, expected)


def _validate_email(email: Any) -> str:
    pattern = r"[A-Za-z0-9._+\-]+@(?:[A-Za-z0-9](?:[A-Za-z0-9\-]*[A-Za-z0-9])?\.)+[A-Za-z]{2,}"
    if not isinstance(email, str) or len(email) > 100 or not re.fullmatch(pattern, email):
        fail(400, "VALIDATION_ERROR", "이메일 형식이 올바르지 않습니다.")
    return email.lower()


def _validate_password(password: Any) -> str:
    if not isinstance(password, str) or not (8 <= len(password) <= 64):
        fail(400, "VALIDATION_ERROR", "비밀번호는 8자 이상 64자 이하여야 합니다.")
    if not re.fullmatch(r"[!-~]+", password):
        fail(400, "VALIDATION_ERROR", "비밀번호는 영문, 숫자, 영문 키보드 특수문자만 사용할 수 있습니다.")
    return password


def _validate_nickname(nickname: Any) -> str:
    if not isinstance(nickname, str):
        fail(400, "VALIDATION_ERROR", "닉네임은 2자 이상 12자 이하여야 합니다.")
    if not (2 <= len(nickname) <= 12):
        fail(400, "VALIDATION_ERROR", "닉네임은 2자 이상 12자 이하여야 합니다.")
    if not re.fullmatch(r"[A-Za-z0-9가-힣ㄱ-ㅎㅏ-ㅣ]+", nickname):
        fail(400, "VALIDATION_ERROR", "닉네임은 한글, 영문, 숫자만 사용할 수 있습니다.")
    return nickname


def _env_seed_accounts() -> list[dict[str, str]]:
    candidates = [
        (
            os.getenv("GAME_ADMIN_EMAIL") or os.getenv("ADMIN_EMAIL"),
            os.getenv("GAME_ADMIN_PASSWORD") or os.getenv("ADMIN_PASSWORD"),
            os.getenv("GAME_ADMIN_NICKNAME") or os.getenv("ADMIN_NICKNAME") or "관리자",
            "admin",
        ),
        (
            os.getenv("GAME_USER_EMAIL") or os.getenv("USER_EMAIL"),
            os.getenv("GAME_USER_PASSWORD") or os.getenv("USER_PASSWORD"),
            os.getenv("GAME_USER_NICKNAME") or os.getenv("USER_NICKNAME") or "테스트유저",
            "user",
        ),
    ]
    items: list[dict[str, str]] = []
    for email, password, nickname, role in candidates:
        if email and password:
            items.append(
                {
                    "email": _validate_email(email),
                    "password": password,
                    "nickname": _validate_nickname(nickname),
                    "role": role,
                }
            )
    return items


def _load_words_json() -> dict[str, list[dict[str, Any]]]:
    path = Path(__file__).resolve().with_name("words.json")
    if not path.exists():
        return {"animal": [], "food": []}
    with path.open("r", encoding="utf-8") as fp:
        raw = json.load(fp)
    if isinstance(raw, dict):
        return {
            "animal": list(raw.get("동물", [])),
            "food": list(raw.get("음식", [])),
        }
    return {"animal": [], "food": []}


def _ensure_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        PRAGMA foreign_keys = ON;

        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            nickname TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'user',
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            description TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS words (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category_id INTEGER NOT NULL,
            word TEXT NOT NULL,
            aliases TEXT NOT NULL,
            level TEXT,
            is_active INTEGER NOT NULL DEFAULT 1,
            FOREIGN KEY (category_id) REFERENCES categories(id)
        );

        CREATE TABLE IF NOT EXISTS games (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            category_id INTEGER NOT NULL,
            word_id INTEGER NOT NULL,
            status TEXT NOT NULL,
            used_count INTEGER NOT NULL DEFAULT 0,
            max_count INTEGER NOT NULL DEFAULT 20,
            started_at TEXT NOT NULL,
            ended_at TEXT,
            FOREIGN KEY (user_id) REFERENCES users(id),
            FOREIGN KEY (category_id) REFERENCES categories(id),
            FOREIGN KEY (word_id) REFERENCES words(id)
        );

        CREATE TABLE IF NOT EXISTS game_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            game_id INTEGER NOT NULL,
            seq INTEGER NOT NULL,
            content TEXT NOT NULL,
            kind TEXT NOT NULL,
            reply TEXT NOT NULL,
            idempotency_key TEXT,
            created_at TEXT NOT NULL,
            FOREIGN KEY (game_id) REFERENCES games(id)
        );

        CREATE TABLE IF NOT EXISTS ai_call_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            request_id TEXT NOT NULL,
            user_id INTEGER NOT NULL,
            game_id INTEGER NOT NULL,
            model TEXT,
            status TEXT NOT NULL,
            latency_ms INTEGER,
            error_code TEXT,
            intent TEXT,
            confidence REAL,
            reason TEXT,
            created_at TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id),
            FOREIGN KEY (game_id) REFERENCES games(id)
        );

        CREATE UNIQUE INDEX IF NOT EXISTS idx_game_messages_game_seq
            ON game_messages(game_id, seq);

        CREATE UNIQUE INDEX IF NOT EXISTS idx_game_messages_game_idempotency
            ON game_messages(game_id, idempotency_key)
            WHERE idempotency_key IS NOT NULL;

        CREATE INDEX IF NOT EXISTS idx_games_user_started_at
            ON games(user_id, started_at DESC);

        CREATE INDEX IF NOT EXISTS idx_games_status
            ON games(status);

        CREATE INDEX IF NOT EXISTS idx_ai_call_logs_game_created
            ON ai_call_logs(game_id, created_at DESC);

        CREATE INDEX IF NOT EXISTS idx_ai_call_logs_user_created
            ON ai_call_logs(user_id, created_at DESC);

        CREATE INDEX IF NOT EXISTS idx_words_category_active
            ON words(category_id, is_active);
        """
    )


def _seed_data(conn: sqlite3.Connection) -> None:
    categories = [
        ("animal", "동물", "살아 있는 생물을 맞혀보세요."),
        ("food", "음식", "먹을 수 있는 것을 맞혀보세요."),
    ]
    for code, name, description in categories:
        conn.execute(
            "INSERT OR IGNORE INTO categories(code, name, description) VALUES (?, ?, ?)",
            (code, name, description),
        )

    words_map = _load_words_json()
    category_rows = conn.execute("SELECT id, code FROM categories").fetchall()
    category_ids = {row["code"]: int(row["id"]) for row in category_rows}

    for code in ("animal", "food"):
        category_id = category_ids.get(code)
        if not category_id:
            continue
        exists = conn.execute(
            "SELECT COUNT(*) AS count FROM words WHERE category_id = ?",
            (category_id,),
        ).fetchone()
        if exists and int(exists["count"]) > 0:
            continue
        for item in words_map.get(code, []):
            word = item.get("word")
            if not isinstance(word, str) or not word.strip():
                continue
            aliases = item.get("aliases")
            if not isinstance(aliases, list):
                aliases = []
            safe_aliases = [str(v) for v in aliases if isinstance(v, str)]
            level = item.get("level")
            conn.execute(
                """
                INSERT INTO words(category_id, word, aliases, level, is_active)
                VALUES (?, ?, ?, ?, 1)
                """,
                (
                    category_id,
                    word.strip(),
                    json.dumps(safe_aliases, ensure_ascii=False, separators=(",", ":")),
                    str(level) if level is not None else None,
                ),
            )

    for item in _env_seed_accounts():
        existing = conn.execute("SELECT id FROM users WHERE email = ?", (item["email"],)).fetchone()
        if existing:
            continue
        conn.execute(
            """
            INSERT INTO users(email, password_hash, nickname, role, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                item["email"],
                _hash_password(item["password"]),
                item["nickname"],
                item["role"],
                now(),
            ),
        )


def _init_db(path: str) -> None:
    with _db_lock:
        if path in _seeded_paths:
            return
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(path)
        conn.row_factory = sqlite3.Row
        try:
            _ensure_schema(conn)
            conn.execute("BEGIN IMMEDIATE")
            _seed_data(conn)
            conn.commit()
            _seeded_paths.add(path)
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


@contextlib.contextmanager
def database(write: bool = False) -> Iterator[sqlite3.Connection]:
    path = _db_path()
    _init_db(path)
    conn = sqlite3.connect(path, timeout=30.0)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        if write:
            conn.execute("BEGIN IMMEDIATE")
        yield conn
        if write:
            conn.commit()
    except Exception:
        if write:
            conn.rollback()
        raise
    finally:
        conn.close()


async def current_user(request: Request, token: str | None = Depends(_oauth2)) -> dict[str, Any]:
    if not token:
        fail(401, "UNAUTHORIZED", "인증이 필요합니다.")
    payload = _jwt_decode(token)
    user_id = int(payload["sub"])
    with database() as conn:
        row = conn.execute(
            "SELECT id, email, nickname, role, created_at FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
    if not row:
        fail(401, "UNAUTHORIZED", "인증이 필요합니다.")
    request.state.user_id = user_id
    return account(row)


async def admin(user: dict[str, Any] = Depends(current_user)) -> dict[str, Any]:
    if user["role"] != "admin":
        fail(403, "FORBIDDEN", "권한이 없습니다.")
    return user


async def _auth_body(request: Request) -> dict[str, Any]:
    try:
        body = await request.json()
    except (ValueError, UnicodeError):
        fail(400, "VALIDATION_ERROR", "잘못된 요청입니다.")
    if not isinstance(body, dict):
        fail(400, "VALIDATION_ERROR", "잘못된 요청입니다.")
    return body


@auth.post("/signup", status_code=201)
async def signup(request: Request) -> dict[str, Any]:
    body = await _auth_body(request)
    email = _validate_email(body.get("email"))
    password = _validate_password(body.get("password"))
    nickname = _validate_nickname(body.get("nickname"))

    with database(write=True) as conn:
        existing = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        if existing:
            fail(409, "EMAIL_TAKEN", "이미 가입된 이메일입니다.")
        cursor = conn.execute(
            """
            INSERT INTO users(email, password_hash, nickname, role, created_at)
            VALUES (?, ?, ?, 'user', ?)
            """,
            (email, _hash_password(password), nickname, now()),
        )
        row = conn.execute(
            "SELECT id, email, nickname, role, created_at FROM users WHERE id = ?",
            (cursor.lastrowid,),
        ).fetchone()
    return account(row)


def _login_response(row: sqlite3.Row) -> dict[str, Any]:
    user = account(row)
    return {
        "access_token": _jwt_encode(int(row["id"])),
        "token_type": "bearer",
        "user": {
            "id": user["id"],
            "email": user["email"],
            "nickname": user["nickname"],
            "role": user["role"],
        },
    }


@auth.post("/login")
async def login(request: Request) -> dict[str, Any]:
    body = await _auth_body(request)
    email = _validate_email(body.get("email"))
    password = body.get("password")
    if not isinstance(password, str):
        fail(401, "INVALID_CREDENTIALS", "이메일 또는 비밀번호가 올바르지 않습니다.")
    with database() as conn:
        row = conn.execute(
            "SELECT id, email, password_hash, nickname, role, created_at FROM users WHERE email = ?",
            (email,),
        ).fetchone()
    if not row or not _verify_password(password, row["password_hash"]):
        fail(401, "INVALID_CREDENTIALS", "이메일 또는 비밀번호가 올바르지 않습니다.")
    return _login_response(row)


@auth.post("/token")
async def token(request: Request) -> dict[str, Any]:
    body_bytes = await request.body()
    form = urllib.parse.parse_qs(body_bytes.decode("utf-8"), keep_blank_values=True)
    email = _validate_email((form.get("username") or [""])[0])
    password = (form.get("password") or [""])[0]
    with database() as conn:
        row = conn.execute(
            "SELECT id, email, password_hash, nickname, role, created_at FROM users WHERE email = ?",
            (email,),
        ).fetchone()
    if not row or not _verify_password(password, row["password_hash"]):
        fail(401, "INVALID_CREDENTIALS", "이메일 또는 비밀번호가 올바르지 않습니다.")
    return _login_response(row)


@auth.get("/me")
async def me(user: dict[str, Any] = Depends(current_user)) -> dict[str, Any]:
    return {
        "id": user["id"],
        "email": user["email"],
        "nickname": user["nickname"],
        "role": user["role"],
    }


def install_errors(app: FastAPI) -> None:
    @app.middleware("http")
    async def request_id_middleware(request: Request, call_next):
        request.state.request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex
        try:
            response = await call_next(request)
        except HTTPException:
            raise
        response.headers["X-Request-ID"] = request.state.request_id
        return response

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(request: Request, exc: RequestValidationError):
        return JSONResponse(
            status_code=400,
            content={
                "code": "VALIDATION_ERROR",
                "message": "입력 형식이 올바르지 않습니다.",
                "request_id": _request_id(request),
            },
            headers={"X-Request-ID": _request_id(request)},
        )

    @app.exception_handler(HTTPException)
    async def http_error_handler(request: Request, exc: HTTPException):
        detail = exc.detail
        if isinstance(detail, dict) and "code" in detail and "message" in detail:
            content = {
                "code": detail["code"],
                "message": detail["message"],
                "request_id": _request_id(request),
            }
            return JSONResponse(
                status_code=exc.status_code,
                content=content,
                headers={"X-Request-ID": _request_id(request)},
            )
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": detail},
            headers={"X-Request-ID": _request_id(request)},
        )

    @app.exception_handler(Exception)
    async def unhandled_error_handler(request: Request, exc: Exception):
        return JSONResponse(
            status_code=500,
            content={
                "code": "INTERNAL_SERVER_ERROR",
                "message": "서버 오류가 발생했습니다.",
                "request_id": _request_id(request),
            },
            headers={"X-Request-ID": _request_id(request)},
        )
