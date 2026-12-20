"""백엔드가 부르는 AI 파트의 입구 (docs/api-spec.md 6장).

입력 하나를 LLM에 보내고 (history를 주면 이전 문답도 함께 보낸다), 응답 JSON을 검증한 뒤 계약의 반환 dict로 바꿔 돌려준다.
LLM 응답 JSON의 모양과 변환 규칙은 docs/prompt-spec.md 3~5장.
LLM을 부를 때마다 로그를 남긴다. 로그 코드는 여기 없고 @log_ai_call이 한다 (app/llm/call_log.py).
"""

import json
import re
import time

from app.llm.call_log import CallInfo, log_ai_call
from app.llm.clients import AIError, AITimeoutError, LLMClient, get_llm_client
from app.llm.clients.base import AIFormatError
from app.llm.prompt_loader import build_user_message, render_system_prompt

TIMEOUT_SECONDS = 10.0  # 재시도를 포함한 전체 제한 시간
MAX_ATTEMPTS = 2        # 형식 오류일 때만 1회 재시도

_UNANSWERABLE_TYPES = {"RULE_VIOLATION", "OFF_TOPIC", "SUBJECTIVE", "NOT_YES_NO"}
_TYPES = {"QUESTION", "GUESS"} | _UNANSWERABLE_TYPES
_REPLIES = {"YES", "NO", "UNANSWERABLE"}
# 숫자로 읽을 수 있는 글자. 예: "0.95", "1", ".5"
_NUMBER_TEXT = re.compile(r"[0-9]+(\.[0-9]+)?|\.[0-9]+")


def answer_turn(
    category: str,
    answer: str,
    aliases: list[str],
    user_input: str,
    request_id: str,
    user_id: int,
    game_id: int,
    history: list[dict] | None = None,
) -> dict:
    """성공하면 계약의 7개 키를 가진 dict를 돌려준다.

    history는 같은 게임의 이전 문답이다 (CM71-89). 오래된 것부터: [{"question": "포유류야?", "answer": "YES"}, ...]
    question은 사용자가 입력한 글, answer는 그때 돌려준 답 코드(YES | NO | UNANSWERABLE)다. 정답 단어가 아니다.
    주지 않으면 이번 입력만 보낸다.

    실패하면 AITimeoutError (10초 초과) 또는 AIError (호출 실패, 형식 오류 1회 재시도 후)를 던진다.
    """
    client = get_llm_client()
    system = render_system_prompt(answer, category, aliases)
    user_message = build_user_message(user_input, history)
    deadline = time.perf_counter() + TIMEOUT_SECONDS
    format_error = None

    for attempt in range(1, MAX_ATTEMPTS + 1):
        call = CallInfo(request_id, user_id, game_id, client.model, attempt)
        try:
            return _attempt(client, system, user_message, deadline, call=call)
        except AIFormatError as e:
            format_error = e  # 형식 오류일 때만 한 번 더 부른다

    raise AIError(f"LLM 응답 형식이 틀렸습니다 (재시도 1회 후): {format_error}")


@log_ai_call
def _attempt(client: LLMClient, system: str, user_message: str, deadline: float, *, call: CallInfo) -> dict:
    """LLM을 1번 부르고 계약의 반환 dict로 바꾼다. 로그는 @log_ai_call이 남긴다."""
    remaining = deadline - time.perf_counter()
    if remaining <= 0:
        raise AITimeoutError(f"LLM 응답 시간 초과 ({TIMEOUT_SECONDS:.0f}초)")
    result = client.complete(system, user_message, remaining)
    return _to_contract(_parse(result.text), result.model, result.latency_ms)


def _parse(text: str) -> dict:
    """LLM 응답 텍스트를 읽고 형식을 검증한다 (docs/prompt-spec.md 5장)."""
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        raise AIFormatError("JSON으로 읽을 수 없다") from None
    if not isinstance(data, dict):
        raise AIFormatError("JSON 객체가 아니다")

    missing = [k for k in ("type", "reply", "is_correct", "confidence", "reason") if k not in data]
    if missing:
        raise AIFormatError(f"빠진 필드: {', '.join(missing)}")
    if data["type"] not in _TYPES:
        raise AIFormatError("type이 정해진 값이 아니다")
    if data["reply"] not in _REPLIES:
        raise AIFormatError("reply가 정해진 값이 아니다")
    if not isinstance(data["is_correct"], bool):
        raise AIFormatError("is_correct가 true/false가 아니다")
    confidence = _to_number(data["confidence"])
    if confidence is None or not 0 <= confidence <= 1:
        raise AIFormatError("confidence가 0~1의 숫자가 아니다")
    data["confidence"] = confidence
    if not isinstance(data["reason"], str) or not data["reason"].strip():
        raise AIFormatError("reason이 비어 있거나 문자열이 아니다")
    return data


def _to_number(value) -> float | None:
    """confidence 값을 숫자로 바꾼다. 숫자로 볼 수 없으면 None.

    LLM이 가끔 숫자를 글자로 보낸다 ("confidence": "0.95"). 답 내용은 정상이므로 숫자로 읽어서 받는다.
    """
    # bool은 int의 하위 타입이라 따로 걸러낸다.
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str) and _NUMBER_TEXT.fullmatch(value.strip()):
        return float(value.strip())
    return None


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
