"""AI 파트의 로그를 모두 여기서 다룬다. 기록이 나가는 곳은 두 군데다.

1. AI 호출 로그 파일 (docs/api-spec.md 6장, 12/12 회의 결정): write_ai_call, read_ai_calls
   AI를 한 번 부를 때마다 한 줄을 남긴다. 한 줄이 JSON 객체 하나다 (JSONL). 관리자 화면이 읽는다.
   파일은 날짜별로 나뉜다: <폴더>/2026-12-14.jsonl (한국 시각 기준).
2. 서버 로그 (docs/api-spec.md 7장, REQ-08): log_event
   ai_call_start, ai_call_success, ai_call_fail을 표준 출력에 JSON 한 줄로 찍는다. 개발자가 흐름을 따라갈 때 본다.

LLM을 부르는 함수에 @log_ai_call을 붙이면 둘 다 자동으로 남는다.

환경 변수 (app/config.py에서 읽는다):
    AI_CALL_LOG_DIR  선택. 로그 파일을 둘 폴더. 기본 logs/ai_calls (저장소 루트 기준)
"""

import functools
import json
import logging
import re
import sys
import threading
import time
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from app import config
from app.llm.clients.base import AIError, AIFormatError, AITimeoutError

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[2]
KST = ZoneInfo("Asia/Seoul")

# 한 줄에 들어가는 필드 (docs/prompt-spec.md 8장).
FIELDS = (
    "created_at",   # 기록한 시각. ISO 8601, 한국 시각
    "request_id",
    "user_id",
    "game_id",
    "model",
    "attempt",      # 같은 request_id 안에서 몇 번째 호출인지 (형식 오류 재시도면 2)
    "status",       # success | timeout | error
    "latency_ms",
    "error_code",   # 성공이면 null. AI_TIMEOUT | AI_ERROR | AI_INVALID_RESPONSE
    "intent",       # 아래 넷은 성공일 때만 값이 있다
    "reply",
    "confidence",
    "reason",
    "detail",       # 실패한 줄에만 값이 있다. 왜 실패했는지 (예: "confidence가 0~1의 숫자가 아니다")
)

_lock = threading.Lock()  # 여러 요청이 동시에 써도 줄이 섞이지 않게 한다


def log_dir() -> Path:
    path = Path(config.AI_CALL_LOG_DIR)
    return path if path.is_absolute() else ROOT / path


def write_ai_call(**values) -> None:
    """AI 호출 1건을 오늘 날짜 파일 끝에 한 줄로 붙인다.

    FIELDS에 없는 값은 버리고, 주지 않은 필드는 null로 남긴다.
    기록에 실패해도 예외를 던지지 않는다. 로그 때문에 게임 답변이 막히면 안 된다.
    """
    try:
        now = datetime.now(KST)
        record = {field: values.get(field) for field in FIELDS}
        record["created_at"] = now.isoformat(timespec="seconds")
        line = json.dumps(record, ensure_ascii=False) + "\n"
        folder = log_dir()
        with _lock:
            folder.mkdir(parents=True, exist_ok=True)
            with open(folder / f"{now:%Y-%m-%d}.jsonl", "a", encoding="utf-8") as f:
                f.write(line)
    except Exception:  # 파일 오류뿐 아니라 JSON으로 못 바꾸는 값이 들어와도 여기서 멈춘다
        logger.exception(
            "ai_call_log_write_fail", extra={"request_id": str(values.get("request_id"))}
        )


class InvalidCursorError(ValueError):
    """before 커서가 잘못됐다. 관리자 API(14번)가 잡아서 400 INVALID_CURSOR로 바꾼다."""


# 커서는 "<파일 날짜>:<줄 번호>". 예: 2026-12-15:57 (CM71-81). 줄 번호는 파일의 첫 줄이 1이다.
_CURSOR = re.compile(r"([0-9]{4}-[0-9]{2}-[0-9]{2}):([0-9]+)")


def _is_day(text: str) -> bool:
    """달력에 있는 날짜(YYYY-MM-DD)인지."""
    try:
        return date.fromisoformat(text).isoformat() == text
    except ValueError:
        return False


def _parse_cursor(cursor: str) -> tuple[str, int]:
    """커서를 (파일 날짜, 줄 번호)로 나눈다. 위치로 읽을 수 없으면 InvalidCursorError."""
    match = _CURSOR.fullmatch(cursor) if isinstance(cursor, str) else None
    if match is None:
        raise InvalidCursorError(f"커서 형식이 틀렸습니다: {cursor!r}")
    day, line_no = match[1], int(match[2])
    if not _is_day(day):
        raise InvalidCursorError(f"커서의 날짜가 달력에 없습니다: {cursor!r}")
    if line_no < 1:
        raise InvalidCursorError(f"커서의 줄 번호는 1 이상이어야 합니다: {cursor!r}")
    return day, line_no


def _format_cursor(day: str, line_no: int) -> str:
    return f"{day}:{line_no}"


def _log_files() -> list[Path]:
    """날짜별 로그 파일을 최신 날짜부터 돌려준다. 이름이 날짜가 아닌 파일은 뺀다."""
    files = [path for path in log_dir().glob("*.jsonl") if _is_day(path.stem)]
    return sorted(files, key=lambda path: path.stem, reverse=True)


def _read_lines(path: Path) -> list[str]:
    """파일을 줄 단위로 읽는다. lines[0]이 1번째 줄이다."""
    # splitlines()는 JSON 글자 안에 들어갈 수 있는 다른 줄바꿈 문자(U+2028 등)에서도 잘라서 줄 번호가 밀린다.
    # 그래서 줄바꿈 "\n"으로만 자른다.
    lines = path.read_text(encoding="utf-8").split("\n")
    if lines and lines[-1] == "":
        lines.pop()  # 마지막 줄 끝의 "\n" 뒤에 생기는 빈 조각
    return lines


def read_ai_calls(
    user_id: int | None = None,
    game_id: int | None = None,
    request_id: str | None = None,
    status: str | None = None,
    limit: int | None = 100,
    before: str | None = None,
) -> dict:
    """조건에 맞는 AI 호출 기록을 최신 것부터 limit개까지 돌려준다.

    관리자 API(docs/api-spec.md 13·14번)가 쓴다. 쓰는 방법은 docs/prompt-spec.md 8장.

    - limit: 한 번에 돌려줄 개수. None이면 제한 없이 전부 (13번용).
    - before: 이전 응답의 next_cursor. 그 위치보다 오래된 기록부터 돌려준다. None이면 가장 최신부터.

    돌려주는 값: {"items": [...], "next_cursor": "2026-12-15:57" 또는 None}
    - next_cursor는 items의 마지막 기록 위치다. 더 오래된 기록이 없으면 None.

    before가 잘못됐으면 InvalidCursorError (형식이 틀림, 달력에 없는 날짜, 줄 번호가 0 이하, 그 위치에 줄이 없음).
    """
    if limit is not None and limit < 1:
        raise ValueError(f"limit은 1 이상이어야 합니다: {limit}")

    # 값을 준 조건만 남긴다. 예: {"game_id": 12, "status": "success"}
    wanted = {
        key: value
        for key, value in (("user_id", user_id), ("game_id", game_id), ("request_id", request_id), ("status", status))
        if value is not None
    }

    files = _log_files()
    cursor_day, cursor_line = None, 0
    if before is not None:
        cursor_day, cursor_line = _parse_cursor(before)
        cursor_file = next((path for path in files if path.stem == cursor_day), None)
        if cursor_file is None or cursor_line > len(_read_lines(cursor_file)):
            raise InvalidCursorError(f"커서가 가리키는 로그가 없습니다: {before!r}")
        files = [path for path in files if path.stem <= cursor_day]  # 커서보다 최신 날짜 파일은 볼 필요가 없다

    items: list[dict] = []
    last_cursor = None  # items의 마지막 기록 위치
    for path in files:
        lines = _read_lines(path)
        # 파일의 마지막 줄부터 거꾸로 읽는다. 커서가 있는 파일은 커서 바로 앞줄부터.
        newest = cursor_line - 1 if path.stem == cursor_day else len(lines)
        for line_no in range(newest, 0, -1):
            line = lines[line_no - 1]
            if not line.strip():
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue  # 깨진 줄 하나 때문에 전체 조회가 실패하지 않게 건너뛴다
            if not isinstance(record, dict) or any(record.get(key) != value for key, value in wanted.items()):
                continue
            if limit is not None and len(items) == limit:
                # limit개를 채운 뒤에 하나가 더 있다 = 다음 페이지가 있다
                return {"items": items, "next_cursor": last_cursor}
            items.append(record)
            last_cursor = _format_cursor(path.stem, line_no)
    return {"items": items, "next_cursor": None}


# ---------------------------------------------------------------------------
# 서버 로그 (표준 출력에 JSON 한 줄)
# ---------------------------------------------------------------------------

_LEVELS = {"INFO": logging.INFO, "WARNING": logging.WARNING, "ERROR": logging.ERROR}

# 다른 로그 설정(uvicorn 등)과 섞이지 않게 전용 logger를 쓴다. 줄 전체가 JSON이 되도록 메시지만 찍는다.
_event_logger = logging.getLogger("app.llm.event")
if not _event_logger.handlers:
    _handler = logging.StreamHandler(sys.stdout)
    _handler.setFormatter(logging.Formatter("%(message)s"))
    _event_logger.addHandler(_handler)
    _event_logger.setLevel(logging.INFO)
    _event_logger.propagate = False


def log_event(
    event: str,
    *,
    request_id: str | None,
    user_id: int | None = None,
    game_id: int | None = None,
    level: str = "INFO",
    **fields,
) -> None:
    """서버 로그에 이벤트 한 줄을 남긴다. 형식은 CM71-38에서 정한 것.

    예: {"ts": "2026-12-15T19:30:01+09:00", "level": "INFO", "event": "ai_call_start",
         "request_id": "b1f2...", "user_id": 3, "game_id": 12, "model": "...", "attempt": 1}
    기록에 실패해도 예외를 던지지 않는다.
    """
    try:
        record = {
            "ts": datetime.now(KST).isoformat(timespec="seconds"),
            "level": level,
            "event": event,
            "request_id": request_id,
            "user_id": user_id,
            "game_id": game_id,
            **fields,
        }
        # default=str: UUID처럼 JSON으로 못 바꾸는 값은 글자로 바꿔서 찍는다.
        line = json.dumps(record, ensure_ascii=False, default=str)
        _event_logger.log(_LEVELS.get(level, logging.INFO), line)
    except Exception:
        logger.exception("log_event_fail")


# ---------------------------------------------------------------------------
# 데코레이터: LLM 호출 1번의 앞뒤에서 위 두 가지 로그를 남긴다
# ---------------------------------------------------------------------------


@dataclass
class CallInfo:
    """로그에 적을 값 묶음. LLM 호출 1번마다 하나 만든다."""

    request_id: str
    user_id: int
    game_id: int
    model: str    # 부르려는 모델. 성공하면 실제로 응답한 모델 이름으로 기록한다
    attempt: int  # 같은 request_id 안에서 몇 번째 호출인지


# 로그 파일에만 넣는 값. 서버 로그 줄은 짧게 유지한다 (CM71-38 형식).
_FILE_ONLY = {"status", "confidence", "reason"}


def log_ai_call(func):
    """LLM을 1번 부르는 함수에 붙인다. 그 함수는 call=CallInfo(...)를 받고, 계약의 반환 dict를 돌려줘야 한다.

    - 실행 전: 서버 로그 ai_call_start
    - 정상 반환: 서버 로그 ai_call_success + 로그 파일 1줄 (status success)
    - AIError: 서버 로그 ai_call_fail + 로그 파일 1줄 (status timeout 또는 error). 예외는 그대로 다시 던진다
    """

    @functools.wraps(func)
    def wrapper(*args, call: CallInfo, **kwargs):
        values = {
            "request_id": call.request_id, "user_id": call.user_id, "game_id": call.game_id,
            "model": call.model, "attempt": call.attempt,
        }
        log_event("ai_call_start", **values)
        started = time.perf_counter()
        try:
            turn = func(*args, call=call, **kwargs)
        except AIError as e:
            if isinstance(e, AITimeoutError):
                status, error_code, level = "timeout", "AI_TIMEOUT", "ERROR"
            elif isinstance(e, AIFormatError):
                # 형식 오류는 재시도할 수 있어서 WARNING, 그 밖의 실패는 ERROR.
                status, error_code, level = "error", "AI_INVALID_RESPONSE", "WARNING"
            else:
                status, error_code, level = "error", "AI_ERROR", "ERROR"
            latency_ms = int((time.perf_counter() - started) * 1000)
            _record(
                "ai_call_fail", level,
                {**values, "status": status, "latency_ms": latency_ms, "error_code": error_code, "detail": str(e)},
            )
            raise

        # model은 실제로 응답한 모델 이름으로 덮어쓴다.
        result = {key: turn[key] for key in ("model", "latency_ms", "intent", "reply", "confidence", "reason")}
        _record("ai_call_success", "INFO", {**values, "status": "success", **result})
        return turn

    return wrapper


def _record(event: str, level: str, values: dict) -> None:
    """LLM 호출 1번의 결과를 서버 로그와 로그 파일 양쪽에 남긴다."""
    log_event(event, level=level, **{k: v for k, v in values.items() if k not in _FILE_ONLY})
    write_ai_call(**values)  # FIELDS에 없는 값은 write_ai_call이 버린다
