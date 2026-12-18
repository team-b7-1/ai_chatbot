"""Google Gemini API로 LLM을 부른다 (AI_PROVIDER=gemini).

공식 SDK(google-genai)를 쓴다.

환경 변수 (app/config.py에서 읽고 검증한다):
    GEMINI_API_KEY  필수
    AI_MODEL        선택. 기본 gemini-3.5-flash-lite
"""

import time

from google import genai
from google.genai import errors, types

from app import config
from app.llm.clients.base import AIError, AITimeoutError, LLMResult

DEFAULT_MODEL = "gemini-3.5-flash-lite"


class GeminiClient:
    def __init__(self, api_key: str | None = None, model: str | None = None):
        self.model = model or config.AI_MODEL or DEFAULT_MODEL
        # SDK는 따로 설정하지 않으면 스스로 재시도하지 않는다. 재시도는 answer_turn이 정한다.
        self._client = genai.Client(api_key=api_key or config.GEMINI_API_KEY)

    def complete(self, system: str, user_message: str, timeout: float) -> LLMResult:
        started = time.perf_counter()
        try:
            response = self._client.models.generate_content(
                model=self.model,
                contents=user_message,
                config=types.GenerateContentConfig(
                    system_instruction=system,
                    # 응답을 JSON으로만 받는다. 형식 검증은 answer_turn이 한 번 더 한다.
                    response_mime_type="application/json",
                    # SDK의 제한 시간 단위는 밀리초다.
                    http_options=types.HttpOptions(timeout=max(1, int(timeout * 1000))),
                ),
            )
        except errors.APIError as e:
            if e.code == 504:
                raise AITimeoutError(f"LLM 응답 시간 초과 ({timeout:.0f}초)") from e
            if e.code in (401, 403):
                raise AIError(f"API 키가 올바르지 않거나 권한이 없습니다 ({e.code}).") from e
            if e.code == 429:
                raise AIError("요청 한도를 넘었습니다 (429).") from e
            raise AIError(f"LLM API 오류 ({e.code}): {e.message}") from e
        except Exception as e:
            # SDK가 쓰는 HTTP 라이브러리의 오류 (연결 실패, 제한 시간 초과)가 그대로 올라온다.
            if self._is_timeout(e):
                raise AITimeoutError(f"LLM 응답 시간 초과 ({timeout:.0f}초)") from e
            raise AIError("LLM 서버에 연결하지 못했습니다.") from e

        latency_ms = int((time.perf_counter() - started) * 1000)
        text = response.text
        if not text:
            raise AIError("LLM이 빈 응답을 돌려주었습니다.")
        return LLMResult(text=text.strip(), model=response.model_version or self.model, latency_ms=latency_ms)

    @staticmethod
    def _is_timeout(error: Exception) -> bool:
        """HTTP 라이브러리 종류와 상관없이, 이름에 Timeout이 들어간 오류면 시간 초과로 본다."""
        return any("Timeout" in cls.__name__ for cls in type(error).__mro__)
