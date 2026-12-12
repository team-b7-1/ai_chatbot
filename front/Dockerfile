FROM debian:bookworm-slim AS flutter-build
ARG FLUTTER_VERSION=3.50.2
ARG LOCAL_GAME_API=false
ENV FLUTTER_SUPPRESS_ANALYTICS=true \
    PATH="/opt/flutter/bin:${PATH}"
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl git unzip xz-utils zip \
    && rm -rf /var/lib/apt/lists/* \
    && git init /opt/flutter \
    && git -C /opt/flutter remote add origin https://github.com/flutter/flutter.git \
    && git -C /opt/flutter fetch --depth=1 origin "refs/tags/${FLUTTER_VERSION}:refs/tags/${FLUTTER_VERSION}" \
    && git -C /opt/flutter checkout -b stable "refs/tags/${FLUTTER_VERSION}" \
    && test "$(git -C /opt/flutter describe --tags --exact-match HEAD)" = "${FLUTTER_VERSION}" \
    && flutter precache --web
WORKDIR /app
COPY pubspec.yaml pubspec.lock ./
RUN flutter pub get
COPY lib/ lib/
COPY web/ web/
COPY assets/ assets/
RUN flutter build web --release --no-pub --dart-define=LOCAL_GAME_API=${LOCAL_GAME_API}

FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    GAME_DB_PATH=/data/games.sqlite3 \
    TEAM_GAME_DB_PATH=/data/team-games.sqlite3
WORKDIR /app
COPY server/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt \
    && groupadd --system app \
    && useradd --system --gid app --no-create-home app \
    && install -d -o app -g app /data
COPY server/app.py server/game.py server/team_store.py server/team_game.py server/team_ai.py server/words.json ./server/
COPY --from=flutter-build /app/build/web ./build/web
USER app
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "server.app:app", "--host", "0.0.0.0", "--port", "8000"]
