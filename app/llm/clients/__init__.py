"""AI_PROVIDER 값에 맞는 LLM 클라이언트를 골라 준다."""

from functools import lru_cache

from app.llm import config

from app.llm.clients.base import AIError, AITimeoutError, LLMClient, LLMResult

__all__ = ["AIError", "AITimeoutError", "LLMClient", "LLMResult", "get_llm_client"]


def get_llm_client(provider: str | None = None) -> LLMClient:
    """provider를 주지 않으면 설정의 AI_PROVIDER를 쓴다. 없으면 mock이다 (app/llm/config.py).

    같은 provider의 클라이언트는 한 번만 만들어 다시 쓴다.
    """
    resolved = (provider or config.AI_PROVIDER).strip().lower()
    config.check_ai_settings(resolved)  # 모르는 제공자거나 키가 없으면 AIError
    return _create_client(resolved)


@lru_cache(maxsize=4)
def _create_client(provider: str) -> LLMClient:
    if provider == "mock":
        from app.llm.clients.mock_client import MockClient

        return MockClient()
    if provider == "codyssey":
        from app.llm.clients.codyssey_client import CodysseyClient

        return CodysseyClient()
    if provider == "gemini":
        from app.llm.clients.gemini_client import GeminiClient

        return GeminiClient()
    raise AIError(f"알 수 없는 AI_PROVIDER: {provider}")
