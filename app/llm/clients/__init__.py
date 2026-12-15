"""AI_PROVIDER 값에 맞는 LLM 클라이언트를 골라 준다."""

import os
from functools import lru_cache

from app.llm.clients.base import AIError, AIFormatError, AITimeoutError, LLMClient, LLMResult

__all__ = ["AIError", "AIFormatError", "AITimeoutError", "LLMClient", "LLMResult", "get_llm_client"]


def get_llm_client(provider: str | None = None) -> LLMClient:
    """provider를 주지 않으면 .env의 AI_PROVIDER를 쓴다. 없으면 mock이다.

    같은 provider의 클라이언트는 한 번만 만들어 다시 쓴다.
    """
    resolved = (provider or os.environ.get("AI_PROVIDER") or "mock").strip().lower()
    return _create_client(resolved)


@lru_cache(maxsize=4)
def _create_client(provider: str) -> LLMClient:
    if provider == "mock":
        from app.llm.clients.mock_client import MockClient

        return MockClient()
    if provider == "codyssey":
        from app.llm.clients.codyssey_client import CodysseyClient

        return CodysseyClient()
    raise AIError(f"알 수 없는 AI_PROVIDER: {provider} (mock | codyssey)")
