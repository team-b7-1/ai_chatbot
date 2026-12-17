"""LLM 호출의 공통 약속.

provider마다 파일을 하나씩 두고, 모두 LLMClient.complete() 하나만 구현한다.
answer_turn은 이 약속만 알고 어느 provider인지는 모른다.
"""

from dataclasses import dataclass
from typing import Protocol


@dataclass
class LLMResult:
    text: str        # LLM이 돌려준 원본 텍스트
    model: str       # 실제로 응답한 모델 이름
    latency_ms: int  # 호출에 걸린 시간


class AIError(Exception):
    """LLM 호출 실패, 또는 응답 형식 오류 (docs/api-spec.md 6장)."""


class AITimeoutError(AIError):
    """LLM 응답 시간 초과 (docs/api-spec.md 6장)."""


class AIFormatError(AIError):
    """LLM 응답이 약속한 JSON 형식이 아니다.

    answer_turn 안에서 재시도 신호로 쓴다. 재시도 후에도 틀리면 AIError로 바뀌어 나가므로 백엔드는 이 오류를 볼 일이 없다.
    """


class LLMClient(Protocol):
    def complete(self, system: str, user_message: str, timeout: float) -> LLMResult:
        """시스템 프롬프트와 메시지 하나를 보내고 응답 텍스트를 받는다.

        시간 초과는 AITimeoutError, 그 밖의 실패는 AIError를 던진다.
        """
        ...
