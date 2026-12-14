"""백엔드가 부르는 AI 파트의 입구 (docs/api-spec.md 6장).

입력 하나를 LLM에 보내고 (이전 문답은 보내지 않는다), 응답 JSON을 검증한 뒤 계약의 반환 dict로 바꿔 돌려준다.
LLM 응답 JSON의 모양과 변환 규칙은 docs/prompt-spec.md 3~5장.
LLM을 부를 때마다 AI 호출 로그 파일에 한 줄 남긴다 (app/llm/call_log.py).
"""

import json
import logging
import time
from functools import lru_cache

from app.llm.call_log import write_ai_call
from app.llm.clients import AIError, AITimeoutError, LLMClient, get_llm_client
from app.llm.prompt_loader import build_user_message, render_system_prompt

logger = logging.getLogger(__name__)

TIMEOUT_SECONDS = 10.0  # 재시도를 포함한 전체 제한 시간
MAX_ATTEMPTS = 2        # 형식 오류일 때만 1회 재시도

_UNANSWERABLE_TYPES = {"RULE_VIOLATION", "OFF_TOPIC", "SUBJECTIVE", "NOT_YES_NO"}
_TYPES = {"QUESTION", "GUESS"} | _UNANSWERABLE_TYPES
_REPLIES = {"YES", "NO", "UNANSWERABLE"}


class _FormatError(ValueError):
    """LLM 응답이 약속한 JSON 형식이 아니다."""


def answer_turn(
    category: str,
    answer: str,
    aliases: list[str],
    user_input: str,
    request_id: str,
    user_id: int,
    game_id: int,
) -> dict:
    """성공하면 계약의 7개 키를 가진 dict를 돌려준다.

    실패하면 AITimeoutError (10초 초과) 또는 AIError (호출 실패, 형식 오류 1회 재시도 후)를 던진다.
    """
    client = _client()
    system = render_system_prompt(answer, category, aliases)
    user_message = build_user_message(user_input)
    deadline = time.perf_counter() + TIMEOUT_SECONDS
    format_error = None

    for attempt in range(1, MAX_ATTEMPTS + 1):
        log = {
            "request_id": request_id, "user_id": user_id, "game_id": game_id,
            "model": client.model, "attempt": attempt,
        }
        remaining = deadline - time.perf_counter()
        if remaining <= 0:
            _log_fail(log, "AI_TIMEOUT", 0)
            raise AITimeoutError(f"LLM 응답 시간 초과 ({TIMEOUT_SECONDS:.0f}초)")

        logger.info("ai_call_start", extra=log)
        started = time.perf_counter()
        try:
            result = client.complete(system, user_message, remaining)
        except AIError as e:
            code = "AI_TIMEOUT" if isinstance(e, AITimeoutError) else "AI_ERROR"
            _log_fail(log, code, _elapsed_ms(started))
            raise

        try:
            data = _parse(result.text)
        except _FormatError as e:
            format_error = e
            _log_fail(log, "AI_INVALID_RESPONSE", result.latency_ms, detail=str(e))
            continue

        turn = _to_contract(data, result.model, result.latency_ms)
        logger.info(
            "ai_call_success",
            extra={**log, "latency_ms": result.latency_ms, "intent": turn["intent"], "reply": turn["reply"]},
        )
        write_ai_call(
            **{**log, "model": result.model}, status="success", latency_ms=result.latency_ms,
            intent=turn["intent"], reply=turn["reply"], confidence=turn["confidence"], reason=turn["reason"],
        )
        return turn

    raise AIError(f"LLM 응답 형식이 틀렸습니다 (재시도 1회 후): {format_error}")


@lru_cache(maxsize=1)
def _client() -> LLMClient:
    """AI_PROVIDER에 맞는 클라이언트를 한 번만 만들어 다시 쓴다."""
    return get_llm_client()


def _parse(text: str) -> dict:
    """LLM 응답 텍스트를 읽고 형식을 검증한다 (docs/prompt-spec.md 5장)."""
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        raise _FormatError("JSON으로 읽을 수 없다") from None
    if not isinstance(data, dict):
        raise _FormatError("JSON 객체가 아니다")

    missing = [k for k in ("type", "reply", "is_correct", "confidence", "reason") if k not in data]
    if missing:
        raise _FormatError(f"빠진 필드: {', '.join(missing)}")
    if data["type"] not in _TYPES:
        raise _FormatError("type이 정해진 값이 아니다")
    if data["reply"] not in _REPLIES:
        raise _FormatError("reply가 정해진 값이 아니다")
    if not isinstance(data["is_correct"], bool):
        raise _FormatError("is_correct가 true/false가 아니다")
    confidence = data["confidence"]
    # bool은 int의 하위 타입이라 따로 걸러낸다.
    if isinstance(confidence, bool) or not isinstance(confidence, (int, float)) or not 0 <= confidence <= 1:
        raise _FormatError("confidence가 0~1의 숫자가 아니다")
    if not isinstance(data["reason"], str) or not data["reason"].strip():
        raise _FormatError("reason이 비어 있거나 문자열이 아니다")
    return data


def _to_contract(data: dict, model: str, latency_ms: int) -> dict:
    """LLM 응답 JSON을 계약의 반환 dict로 바꾼다 (docs/prompt-spec.md 4장).

    type을 기준으로 값을 정해서, LLM이 필드끼리 맞지 않게 답해도 반환값은 어긋나지 않게 한다.
    """
    type_ = data["type"]
    reason = data["reason"].strip()

    if type_ == "GUESS":
        # 정답 시도의 reply는 is_correct에서 정한다: 맞으면 YES, 틀리면 NO.
        intent, is_correct = "guess", data["is_correct"]
        reply = "YES" if is_correct else "NO"
    elif type_ == "QUESTION":
        intent, is_correct, reply = "question", False, data["reply"]
    else:
        intent, is_correct, reply = "question", False, "UNANSWERABLE"
        reason = f"[{type_}] {reason}"

    return {
        "intent": intent,
        "reply": reply,
        "is_correct": is_correct,
        "confidence": float(data["confidence"]),
        "reason": reason,
        "model": model,
        "latency_ms": latency_ms,
    }


def _log_fail(log: dict, error_code: str, latency_ms: int, detail: str | None = None) -> None:
    # 형식 오류는 재시도할 수 있어서 WARNING, 그 밖의 실패는 ERROR.
    level = logging.WARNING if error_code == "AI_INVALID_RESPONSE" else logging.ERROR
    extra = {**log, "latency_ms": latency_ms, "error_code": error_code}
    if detail:
        extra["detail"] = detail
    logger.log(level, "ai_call_fail", extra=extra)
    status = "timeout" if error_code == "AI_TIMEOUT" else "error"
    write_ai_call(**log, status=status, latency_ms=latency_ms, error_code=error_code)


def _elapsed_ms(started: float) -> int:
    return int((time.perf_counter() - started) * 1000)
