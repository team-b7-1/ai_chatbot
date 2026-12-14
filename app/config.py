import os

from dotenv import load_dotenv

# .env 파일의 값을 환경 변수로 불러온다
load_dotenv()

SECRET_KEY = os.getenv("SECRET_KEY", "")
DATABASE_URL = os.getenv("DATABASE_URL") or "sqlite:///./app.db"
ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")

# 로그인 유지 시간: 24시간 (API 명세 3장)
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24