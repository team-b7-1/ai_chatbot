"""AI 호출 기록을 JSON 로그 파일에 남기고 읽는다 (docs/api-spec.md 6장, 12/12 회의 결정).

AI를 한 번 부를 때마다 한 줄을 남긴다. 한 줄이 JSON 객체 하나다 (JSONL).
파일은 날짜별로 나뉜다: <폴더>/2026-12-14.jsonl (한국 시각 기준).

환경 변수:
    AI_CALL_LOG_DIR  선택. 로그 파일을 둘 폴더. 기본 logs/ai_calls (저장소 루트 기준)
"""

import json
import logging
import os
import threading
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DIR = "logs/ai_calls"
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
)

_lock = threading.Lock()  # 여러 요청이 동시에 써도 줄이 섞이지 않게 한다


def log_dir() -> Path:
    path = Path(os.environ.get("AI_CALL_LOG_DIR") or DEFAULT_DIR)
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


def read_ai_calls(
    user_id: int | None = None,
    game_id: int | None = None,
    request_id: str | None = None,
    status: str | None = None,
) -> list[dict]:
    """조건에 맞는 AI 호출 기록을 오래된 것부터 돌려준다. 조건을 주지 않으면 전부 돌려준다.

    관리자 API(docs/api-spec.md 13·14번)가 쓴다.
    """
    # 값을 준 조건만 남긴다. 예: {"game_id": 12, "status": "success"}
    wanted = {
        key: value
        for key, value in (("user_id", user_id), ("game_id", game_id), ("request_id", request_id), ("status", status))
        if value is not None
    }

    records: list[dict] = []
    # 파일 이름이 날짜라서 이름순으로 읽으면 시간순이 된다.
    for path in sorted(log_dir().glob("*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue  # 깨진 줄 하나 때문에 전체 조회가 실패하지 않게 건너뛴다
            if all(record.get(key) == value for key, value in wanted.items()):
                records.append(record)
    return records
