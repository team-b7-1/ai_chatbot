"""AI 파트가 쓰는 환경변수를 한 곳에서 읽고 검증한다.

AI 코드는 os.environ을 직접 읽지 않고 이 파일의 값을 쓴다.
    from app.llm import config
    config.GEMINI_API_KEY

값은 이 파일을 처음 불러올 때 한 번 읽는다. .env를 고쳤으면 프로그램을 다시 켜야 반영된다.

TODO: 백엔드 공통 설정 파일(app/config.py, PR #19)이 merge되면 그쪽으로 옮긴다 (PR #18 리뷰 1번).
"""

import os

from dotenv import load_dotenv

# .env 파일의 값을 환경 변수로 불러온다. 이미 있는 환경 변수는 덮어쓰지 않는다.
load_dotenv()

PROVIDERS = ("mock", "gemini", "codyssey")


def _get(name: str) -> str:
    return (os.getenv(name) or "").strip()


# 어느 제공자를 쓸지. 비우면 mock (키 없이 가짜 응답)
AI_PROVIDER = _get("AI_PROVIDER").lower() or "mock"
# 모델 ID. 비우면 제공자별 기본 모델
AI_MODEL = _get("AI_MODEL")

# AI_PROVIDER=gemini 일 때
GEMINI_API_KEY = _get("GEMINI_API_KEY")

# AI_PROVIDER=codyssey 일 때
CODYSSEY_OPENAI_API_KEY = _get("CODYSSEY_OPENAI_API_KEY")
CODYSSEY_OPENAI_BASE_URL = _get("CODYSSEY_OPENAI_BASE_URL") or "https://copa.codyssey.kr/v1"

# 제공자마다 꼭 있어야 하는 값
_REQUIRED = {
    "mock": {},
    "gemini": {"GEMINI_API_KEY": GEMINI_API_KEY},
    "codyssey": {"CODYSSEY_OPENAI_API_KEY": CODYSSEY_OPENAI_API_KEY},
}


def check_ai_settings(provider: str | None = None) -> None:
    """제공자 이름이 맞는지, 그 제공자에 필요한 키가 있는지 확인한다. 틀리면 AIError.

    provider를 주지 않으면 AI_PROVIDER를 확인한다.
    클라이언트를 만들기 전에 불린다. 서버가 켜질 때 미리 불러서 일찍 알아챌 수도 있다.
    """
    from app.llm.clients.base import AIError  # 여기서 불러와야 서로 불러오는 순환이 생기지 않는다

    provider = provider or AI_PROVIDER
    if provider not in PROVIDERS:
        raise AIError(f"알 수 없는 AI_PROVIDER: {provider} ({' | '.join(PROVIDERS)})")
    missing = [name for name, value in _REQUIRED[provider].items() if not value]
    if missing:
        raise AIError(f"AI_PROVIDER={provider} 인데 .env에 값이 없습니다: {', '.join(missing)}")
