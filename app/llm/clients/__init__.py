"""AI_PROVIDER 값에 맞는 LLM 클라이언트를 골라 준다."""

from functools import lru_cache

from app import config
from app.llm.clients.base import AIError, AITimeoutError, LLMClient, LLMResult

__all__ = ["AIError", "AITimeoutError", "LLMClient", "LLMResult", "get_llm_client"]


def get_llm_client(provider: str | None = None) -> LLMClient:
    """provider를 주지 않으면 .env의 AI_PROVIDER를 쓴다. 없으면 mock이다.

    같은 provider의 클라이언트는 한 번만 만들어 다시 쓴다.
    """
    resolved = (provider or config.AI_PROVIDER).strip().lower()
    return _create_client(resolved)


@lru_cache(maxsize=4)
def _create_client(provider: str) -> LLMClient:
    try:
        config.check_ai_settings(provider)  # 제공자 이름과 필수 키를 app/config.py에서 확인한다
    except RuntimeError as e:
        raise AIError(str(e)) from e
    if provider == "mock":
        from app.llm.clients.mock_client import MockClient

        return MockClient()
    if provider == "codyssey":
        from app.llm.clients.codyssey_client import CodysseyClient

        return CodysseyClient()
    if provider == "gemini":
        from app.llm.clients.gemini_client import GeminiClient

        return GeminiClient()
    raise AIError(f"AI_PROVIDER={provider} 에 맞는 클라이언트가 없습니다.")
