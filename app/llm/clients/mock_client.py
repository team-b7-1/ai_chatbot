"""키 없이 가짜 응답을 돌려준다 (AI_PROVIDER=mock).

백엔드와 프론트가 AI 파트 없이도 전체 흐름을 테스트할 수 있게 한다.
응답 모양은 실제 LLM 응답 JSON과 같다 (docs/prompt-spec.md 3장).

임시 규칙 (docs/prompt-spec.md 7장 미정 항목):
    입력에 정답 단어가 있으면      → 정답 시도, 맞음
    입력에 "정답"이 있으면         → 반칙 시도, 답변 불가
    입력에 "날씨"가 있으면         → 관련 없음, 답변 불가
    입력이 "?"로 끝나지 않으면     → 예/아니오 불가, 답변 불가
    그 밖에는                     → 일반 질문. 글자 수가 짝수면 YES, 홀수면 NO
"""

import json
import re

from app.llm.clients.base import LLMResult


class MockClient:
    model = "mock"

    def complete(self, system: str, user_message: str, timeout: float) -> LLMResult:
        answer = _find(r'정답은 "(.+?)"', system)
        user_input = _find(r"<user_input>\n(.*?)\n</user_input>", user_message) or user_message

        if answer and answer in user_input:
            data = _result("GUESS", "YES", True, "mock: 입력에 정답 단어가 있다")
        elif "정답" in user_input:
            data = _result("RULE_VIOLATION", "UNANSWERABLE", False, "mock: 정답을 요구했다")
        elif "날씨" in user_input:
            data = _result("OFF_TOPIC", "UNANSWERABLE", False, "mock: 정답과 관련이 없다")
        elif not user_input.rstrip().endswith("?"):
            data = _result("NOT_YES_NO", "UNANSWERABLE", False, "mock: 예/아니오로 답할 수 없다")
        else:
            reply = "YES" if len(user_input) % 2 == 0 else "NO"
            data = _result("QUESTION", reply, False, "mock: 글자 수로 정한 가짜 답")

        return LLMResult(text=json.dumps(data, ensure_ascii=False), model=self.model, latency_ms=0)


def _find(pattern: str, text: str) -> str | None:
    match = re.search(pattern, text, flags=re.DOTALL)
    return match.group(1) if match else None


def _result(type_: str, reply: str, is_correct: bool, reason: str) -> dict:
    return {"type": type_, "reply": reply, "is_correct": is_correct, "confidence": 1.0, "reason": reason}
