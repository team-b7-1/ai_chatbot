"""Codyssey 게이트웨이(copa.codyssey.kr)를 거쳐 LLM을 부른다.

게이트웨이의 OpenAI 호환 채팅 엔드포인트(/v1/chat/completions)를 쓴다.
발급받은 키는 OpenAI 본사 키가 아니라 게이트웨이용 virtual key라서 base_url을 꼭 지정해야 한다.

환경 변수:
    CODYSSEY_OPENAI_API_KEY   필수
    CODYSSEY_OPENAI_BASE_URL  선택. 기본 https://copa.codyssey.kr/v1 (끝에 /v1 포함)
    AI_MODEL                  선택. 기본 gpt-5.4-mini (게이트웨이 모델 표의 모델 ID)
"""

import os
import time

import openai

from app.llm.clients.base import AIError, AITimeoutError, LLMResult

DEFAULT_BASE_URL = "https://copa.codyssey.kr/v1"
DEFAULT_MODEL = "gpt-5.4-mini"


class CodysseyClient:
    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
    ):
        api_key = api_key or os.environ.get("CODYSSEY_OPENAI_API_KEY")
        if not api_key:
            raise AIError("CODYSSEY_OPENAI_API_KEY 가 설정되지 않았습니다.")
        self.model = model or os.environ.get("AI_MODEL") or DEFAULT_MODEL
        self._client = openai.OpenAI(
            api_key=api_key,
            base_url=base_url or os.environ.get("CODYSSEY_OPENAI_BASE_URL") or DEFAULT_BASE_URL,
            # SDK가 스스로 재시도하면 제한 시간을 넘길 수 있어서 끈다. 재시도는 answer_turn이 정한다.
            max_retries=0,
        )

    def complete(self, system: str, user_message: str, timeout: float) -> LLMResult:
        started = time.perf_counter()
        try:
            response = self._client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user_message},
                ],
                timeout=timeout,
            )
        # APITimeoutError는 APIConnectionError의 하위 클래스라서 먼저 잡는다.
        except openai.APITimeoutError as e:
            raise AITimeoutError(f"LLM 응답 시간 초과 ({timeout:.0f}초)") from e
        except openai.AuthenticationError as e:
            raise AIError("API 키가 올바르지 않습니다 (401).") from e
        except openai.RateLimitError as e:
            raise AIError("요청 한도를 넘었습니다 (429).") from e
        except openai.APIStatusError as e:
            raise AIError(f"LLM API 오류 ({e.status_code}): {e.message}") from e
        except openai.APIConnectionError as e:
            raise AIError("LLM 서버에 연결하지 못했습니다.") from e

        latency_ms = int((time.perf_counter() - started) * 1000)
        text = response.choices[0].message.content if response.choices else None
        if not text:
            raise AIError("LLM이 빈 응답을 돌려주었습니다.")
        return LLMResult(text=text.strip(), model=response.model or self.model, latency_ms=latency_ms)
