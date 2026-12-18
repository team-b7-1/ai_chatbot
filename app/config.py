import logging
import os

from dotenv import load_dotenv

logger = logging.getLogger(__name__)

# .env 파일의 값을 환경 변수로 불러온다
load_dotenv()

# 로그인 토큰(JWT)에 서명할 때 쓰는 비밀키. 없으면 서버가 켜지지 않는다.
JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "")
DATABASE_URL = os.getenv("DATABASE_URL", "")
ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")

# --- AI 파트 ---
# 어느 제공자로 AI를 부를지. 비우면 mock (키 없이 가짜 응답)
AI_PROVIDER = os.getenv("AI_PROVIDER", "").strip().lower() or "mock"
# 모델 ID. 비우면 제공자별 기본 모델을 쓴다
AI_MODEL = os.getenv("AI_MODEL", "").strip()
# AI_PROVIDER=gemini 일 때 쓰는 값
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
# AI_PROVIDER=codyssey 일 때 쓰는 값
CODYSSEY_OPENAI_API_KEY = os.getenv("CODYSSEY_OPENAI_API_KEY", "").strip()
CODYSSEY_OPENAI_BASE_URL = os.getenv("CODYSSEY_OPENAI_BASE_URL", "").strip() or "https://copa.codyssey.kr/v1"
# AI 호출 로그 파일을 둘 폴더. 상대 경로면 저장소 루트 기준
AI_CALL_LOG_DIR = os.getenv("AI_CALL_LOG_DIR", "").strip() or "logs/ai_calls"

# AI 제공자마다 꼭 있어야 하는 값
AI_REQUIRED_SETTINGS = {
    "mock": {},
    "gemini": {"GEMINI_API_KEY": GEMINI_API_KEY},
    "codyssey": {"CODYSSEY_OPENAI_API_KEY": CODYSSEY_OPENAI_API_KEY},
}

# 브라우저에서 API를 부를 수 있는 프론트 주소 목록 (쉼표로 구분). 비우면 배포 주소만 허용
CORS_ALLOW_ORIGINS = [
    origin.strip().rstrip("/")
    for origin in (os.getenv("CORS_ALLOW_ORIGINS", "").strip() or "https://cm71.unbrdn.me").split(",")
    if origin.strip()
]

# 비밀번호 해시(Argon2)를 동시에 몇 개까지 계산할지. 1개에 메모리 약 64MB라 작은 서버를 보호한다
PASSWORD_HASH_CONCURRENCY = max(1, int(os.getenv("PASSWORD_HASH_CONCURRENCY", "").strip() or "4"))

# 로그인 유지 시간: 24시간 (API 명세 3장). 초 단위
ACCESS_TOKEN_EXPIRE_SECONDS = 60 * 60 * 24

if not DATABASE_URL:
    DATABASE_URL = "sqlite:///./app.db"
    logger.warning("DATABASE_URL이 없어 기본값(%s)을 씁니다", DATABASE_URL)


def check_required_settings() -> None:
    """서버가 켜질 때 꼭 필요한 값이 있는지 확인한다. 없으면 서버를 띄우지 않는다."""
    missing = [name for name, value in {"JWT_SECRET_KEY": JWT_SECRET_KEY}.items() if not value]
    if missing:
        raise RuntimeError(f".env에 필수 값이 없습니다: {', '.join(missing)}")


def check_ai_settings(provider: str | None = None) -> None:
    """AI 제공자 이름이 맞는지, 그 제공자에 필요한 키가 있는지 확인한다.

    provider를 주지 않으면 AI_PROVIDER를 확인한다. AI 클라이언트를 만들기 전에 불린다.
    """
    provider = provider or AI_PROVIDER
    if provider not in AI_REQUIRED_SETTINGS:
        raise RuntimeError(f"알 수 없는 AI_PROVIDER: {provider} ({' | '.join(AI_REQUIRED_SETTINGS)})")
    missing = [name for name, value in AI_REQUIRED_SETTINGS[provider].items() if not value]
    if missing:
        raise RuntimeError(f"AI_PROVIDER={provider} 인데 .env에 값이 없습니다: {', '.join(missing)}")
