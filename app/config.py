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