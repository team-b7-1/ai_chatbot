# 백엔드(FastAPI) 이미지. 프론트 이미지는 front/Dockerfile에 따로 있다.
FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    # DB 파일과 AI 호출 로그는 /data 한곳에 둔다. compose가 이 폴더를 볼륨으로 붙인다.
    DATABASE_URL=sqlite:////data/app.db \
    AI_CALL_LOG_DIR=/data/logs/ai_calls

WORKDIR /srv

COPY requirements.txt ./
RUN pip install -r requirements.txt \
    && groupadd --system app \
    && useradd --system --gid app --no-create-home app \
    && install -d -o app -g app /data

COPY app/ app/

USER app
EXPOSE 8000

# SQLite를 쓰고 메모리가 작은 서버라 워커는 1개로 둔다.
# 앞단(Cloudflare Tunnel)이 넘겨주는 X-Forwarded-* 헤더를 믿는다. 포트는 compose에서 127.0.0.1에만 연다.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips=*"]
