# AI 스무고개

AI가 출제자가 되어 "예 / 아니오 / 답변 불가"로만 답하고, 사용자가 20번 안에 정답을 맞히는 웹 게임이다.
Codyssey Term Project "웹 기반 AI 챗봇 서비스 개발" (팀 b7-1) 결과물이다.

| 항목 | 주소 |
|---|---|
| 서비스 (웹) | https://cm71.unbrdn.me |
| API | https://cm71-api.unbrdn.me (상태 확인: [`/api/health`](https://cm71-api.unbrdn.me/api/health)) |
| 저장소 | https://github.com/team-b7-1/ai_chatbot |

> 이 문서의 구현 상태는 2026-12-20 밤 `main` 기준이다.

## 1. 프로젝트 개요

**문제 정의.** 스무고개는 출제자와 질문자가 있어야 할 수 있다. 출제자 역할을 AI에 맡기면 혼자서도 언제든 할 수 있다. 다만 AI가 정답을 흘리거나 답이 흔들리면 게임이 되지 않는다. 그래서 정답은 서버가 단어 목록에서 고르고, AI의 답은 정해진 값(`YES` / `NO` / `UNANSWERABLE`)으로만 받는다.

**타겟 사용자.** 혼자서 짧게 추리 게임을 즐기려는 사람. 웹 브라우저만 있으면 된다.

**핵심 시나리오.**

1. 회원가입 후 로그인한다.
2. 카테고리(동물, 음식)를 고르면 서버가 정답 단어를 하나 뽑아 게임을 시작한다.
3. 입력창 하나에 질문이나 정답 시도를 적는다. AI가 질문인지 정답 시도인지 판단하고 답한다.
4. 입력 한 번에 횟수가 1 줄어든다. 20번 안에 맞히면 성공, 다 쓰면 실패, 중간에 포기할 수 있다.
5. 끝난 게임의 문답과 내 전적을 다시 볼 수 있다.

게임 규칙 전체는 [`docs/game-rules.md`](docs/game-rules.md)에 있다.

## 2. 시스템 구조

```mermaid
flowchart LR
  U[브라우저] -->|HTTPS| P[Cloudflare Pages<br/>Flutter 웹]
  U -->|HTTPS /api| T[Cloudflare Tunnel]
  T --> B[FastAPI 백엔드<br/>Docker, 오라클 VM]
  B --> D[(SQLite<br/>Docker 볼륨)]
  B --> L[AI 호출 로그<br/>날짜별 JSONL]
  B -->|서버에서만 호출| A[AI API<br/>Codyssey 게이트웨이 / Gemini]
```

| 컴포넌트 | 역할 | 위치 |
|---|---|---|
| 프론트 | Flutter 웹. 화면, 토큰 저장, `reply` 코드를 화면 문구로 바꿈 | `front/`, Cloudflare Pages |
| 백엔드 | FastAPI. 인증, 게임 진행, 횟수 차감, 문답 저장 | `app/`, 오라클 VM의 Docker |
| AI 모듈 | `answer_turn` 함수. 프롬프트 구성, AI 호출, 응답 형식 검증, 재시도 1회, 제한 시간 10초 | `app/llm/` |
| DB | SQLite 파일 하나. Docker 볼륨에 둔다 | `/data/app.db` |
| 터널 | 서버 포트를 열지 않고 API 주소를 백엔드에 연결 | Cloudflare Tunnel |

- AI 키는 서버의 `.env`에만 있다. 브라우저는 AI 제공사를 직접 부르지 않는다.
- 프론트와 API의 주소가 달라 백엔드가 CORS로 프론트 주소만 허용한다.

```text
app/
  main.py          앱 시작, 라우터 등록, CORS
  config.py        환경 변수 읽기
  routers/         API 주소별 입구 (auth, categories, games)
  services/        처리 순서
  repositories/    DB 조회·저장
  models/          테이블 (users, categories, words, games, game_messages)
  llm/             AI 호출, 프롬프트, AI 호출 로그
  data/words.json  정답 단어 200개
  tests/           테스트
front/             Flutter 프론트와 프론트용 테스트 서버
deploy/            서버 배포 문서, DB 백업 스크립트
docs/              명세와 팀 규칙
```

## 3. API 명세

전체 명세(요청·응답 예시, 에러 코드, 처리 순서)는 [`docs/api-spec.md`](docs/api-spec.md)에 있다. 주소는 모두 `/api`로 시작하고, 로그인이 필요한 API는 `Authorization: Bearer <토큰>` 헤더를 쓴다.

| # | API | 로그인 | 설명 | 상태 |
|---|---|---|---|---|
| 1 | `POST /api/auth/signup` | - | 회원가입 | 배포됨 |
| 2 | `POST /api/auth/login` | - | 로그인, 토큰 발급 | 배포됨 |
| 3 | `GET /api/auth/me` | 필요 | 내 정보 | 배포됨 |
| 4 | `GET /api/categories` | 필요 | 카테고리 목록 | 배포됨 |
| 5 | `POST /api/games` | 필요 | 게임 시작 | 배포됨 |
| 6 | `POST /api/games/{game_id}/messages` | 필요 | 질문·정답 입력 | 배포됨 |
| 7 | `POST /api/games/{game_id}/give-up` | 필요 | 게임 포기 | 배포됨 |
| 8 | `GET /api/games/{game_id}` | 필요 | 게임 상세와 문답 | 배포됨 |
| 9 | `GET /api/games` | 필요 | 내 게임 목록 | 배포됨 |
| 10 | `GET /api/me/stats` | 필요 | 내 전적 | 배포됨 |
| 11 | `GET /api/admin/users` | 관리자 | 사용자 목록 | 배포됨 |
| 12 | `GET /api/admin/games` | 관리자 | 게임 기록 (사용자·상태로 거르기) | 배포됨 |
| 13 | `GET /api/admin/games/{game_id}` | 관리자 | 게임 상세와 AI 판단 근거 | 배포됨 |
| 14 | `GET /api/admin/logs` | 관리자 | AI 호출 로그 (최신순, 커서 방식) | 배포됨 |
| 15 | `GET /api/health` | - | 배포 확인 | 배포됨 |

**예시 1. 로그인**

```json
// POST /api/auth/login 요청
{ "email": "user@example.com", "password": "password123" }

// 200
{
  "access_token": "eyJhbGciOi...",
  "token_type": "bearer",
  "user": { "id": 1, "email": "user@example.com", "nickname": "기린박사", "role": "user" }
}
```

**예시 2. 질문 입력**

```json
// POST /api/games/12/messages 요청
{ "content": "다리가 네 개야?" }

// 200
{
  "message": { "seq": 3, "content": "다리가 네 개야?", "kind": "question", "reply": "YES", "created_at": "2026-12-10T19:31:10+09:00" },
  "game": { "id": 12, "status": "in_progress", "used_count": 3, "max_count": 20, "remaining_count": 17, "answer": null, "ended_at": null }
}
```

**에러 응답.** 모든 에러가 같은 모양이다.

```json
{ "code": "AI_TIMEOUT", "message": "AI 응답 시간이 초과됐습니다.", "request_id": "b1f2..." }
```

| HTTP | code | 언제 |
|---|---|---|
| 400 | `VALIDATION_ERROR` | 빈 입력, 100자 초과, 형식 오류 |
| 401 | `UNAUTHORIZED` | 토큰이 없거나 만료됨 |
| 404 | `NOT_FOUND` | 없는 게임, 또는 남의 게임 |
| 409 | `GAME_ENDED` | 이미 끝난 게임 |
| 502 | `AI_ERROR` | AI 호출 실패, 응답 형식 오류 |
| 504 | `AI_TIMEOUT` | AI 응답 10초 초과 |

AI 오류일 때는 횟수를 차감하지 않고 문답도 저장하지 않는다. 사용자는 같은 입력을 다시 보낸다.

## 4. DB 구조

SQLite를 쓴다. 테이블은 서버가 켜질 때 만들어지고, 단어 200개와 관리자 계정도 그때 들어간다 (이미 있으면 건너뛴다).

```mermaid
erDiagram
  users ||--o{ games : "user_id"
  categories ||--o{ words : "category_id"
  categories ||--o{ games : "category_id"
  words ||--o{ games : "word_id (정답)"
  games ||--o{ game_messages : "game_id"
```

| 테이블 | 필드 | 설명 |
|---|---|---|
| `users` | id, email (unique), password_hash, nickname, role (`user`/`admin`), created_at | 회원. 비밀번호는 Argon2 해시로만 저장 |
| `categories` | id, code (unique), name, description | 동물, 음식 |
| `words` | id, category_id, word, aliases, level, is_active | 정답 단어. (`category_id`, `word`) unique |
| `games` | id, user_id, category_id, word_id, status, used_count, max_count, started_at, ended_at | 게임 한 판. `status`는 `in_progress` / `success` / `failed` / `given_up` |
| `game_messages` | id, game_id, seq, content, kind, reply, idempotency_key, request_id, created_at | 입력 한 번과 AI 답. (`game_id`, `seq`) unique |

과제의 대화 로그 최소 필드는 이렇게 대응한다.

| 최소 필드 | 저장 위치 |
|---|---|
| 사용자 식별 | `games.user_id` (`game_messages.game_id`로 연결) |
| 생성 시각 | `game_messages.created_at` |
| 질문 | `game_messages.content` |
| 응답 | `game_messages.reply` |

AI의 판단 근거(`reason`)는 정답이 들어갈 수 있어 DB가 아니라 AI 호출 로그 파일에만 남긴다. `request_id`로 문답과 연결된다.

## 5. 실행 방법

### 로컬 (Python)

Python 3.12 기준이다.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env        # JWT_SECRET_KEY를 채운다. AI_PROVIDER=mock이면 AI 키가 없어도 된다
uvicorn app.main:app --reload
```

- API 문서: http://127.0.0.1:8000/docs
- 테스트: `python -m unittest discover -s app/tests -t .`

### 로컬 (Docker)

```bash
cp .env.example .env
docker compose up --build -d
curl http://127.0.0.1:8000/api/health
```

### 프론트

`front/README.md`를 따른다. 실제 API에 붙이려면 빌드할 때 `--dart-define=GAME_API_ORIGIN=<API 주소>`를 준다.

### 배포

| 대상 | 방식 |
|---|---|
| 프론트 | `develop`에 `front/` 변경이 머지되면 GitHub Actions(`.github/workflows/deploy-front.yml`)가 빌드해 Cloudflare Pages에 올린다 |
| 백엔드 | 오라클 VM에서 Docker Compose로 실행하고 Cloudflare Tunnel로 연결한다. 서버는 `main` 브랜치를 받는다. `main`에 머지한 뒤 서버에서 `git pull`과 `docker compose --profile tunnel up --build -d`를 실행한다 |

서버를 새로 만드는 순서, DB 백업과 복원은 [`deploy/README.md`](deploy/README.md)에 있다.

## 6. 환경 변수

`.env.example`을 복사해 `.env`를 만들고 값을 채운다. 여기에는 이름과 용도만 적는다.

| 이름 | 필수 | 용도 |
|---|---|---|
| `JWT_SECRET_KEY` | 필수 | 로그인 토큰 서명 키. 없으면 서버가 켜지지 않는다. 예: `openssl rand -hex 32` |
| `DATABASE_URL` | 선택 | DB 주소. 비우면 `sqlite:///./app.db` |
| `ADMIN_EMAIL`, `ADMIN_PASSWORD` | 선택 | 서버가 켜질 때 만드는 관리자 계정 |
| `AI_PROVIDER` | 선택 | `mock`(기본값, 키 없이 가짜 응답) / `gemini` / `codyssey` |
| `AI_MODEL` | 선택 | 모델 ID. 비우면 제공자별 기본 모델 |
| `GEMINI_API_KEY` | `gemini`일 때 | Google Gemini API 키 |
| `CODYSSEY_OPENAI_API_KEY` | `codyssey`일 때 | Codyssey 게이트웨이 키 |
| `CODYSSEY_OPENAI_BASE_URL` | 선택 | Codyssey 게이트웨이 주소. 비우면 기본 주소 |
| `CODYSSEY_ANTHROPIC_API_KEY` | 선택 | Anthropic 방식 클라이언트용 키. 클라이언트는 추가 예정이라 아직 쓰이지 않는다 |
| `AI_CALL_LOG_DIR` | 선택 | AI 호출 로그 폴더. 비우면 `logs/ai_calls` |
| `CORS_ALLOW_ORIGINS` | 선택 | API를 부를 수 있는 프론트 주소 (쉼표 구분). 비우면 배포 주소만 |
| `PASSWORD_HASH_CONCURRENCY` | 선택 | 비밀번호 해시 동시 계산 수. 비우면 4 |
| `TUNNEL_TOKEN` | 서버 배포 때만 | Cloudflare Tunnel 토큰 |

## 7. 민감정보 관리

- API 키, 비밀번호, 토큰은 코드와 문서에 쓰지 않고 `.env`로만 넣는다.
- `.env`, `*.db`, `logs/`는 `.gitignore`에 있어 저장소에 올라가지 않는다. 올라가는 것은 값이 빈 `.env.example`뿐이다.
- 서버의 `.env`는 권한 600으로 두고, 프론트 배포 토큰은 GitHub Secrets에 둔다.
- 서버는 SSH 포트만 관리자 IP에 열고, API는 터널로만 받는다.
- 비밀번호는 Argon2 해시로 저장하고 어떤 API도 해시를 내려주지 않는다.

## 8. DB 확인 가이드

대화 로그(질문·응답)는 `game_messages` 테이블에 쌓인다. 확인하는 방법은 세 가지다.

**1) API로 조회**

```bash
# 내 게임 목록
curl -H "Authorization: Bearer <토큰>" https://cm71-api.unbrdn.me/api/games
# 게임 하나의 질문·응답 전체
curl -H "Authorization: Bearer <토큰>" https://cm71-api.unbrdn.me/api/games/12
```

**2) SQL로 조회**

```sql
-- 사용자별 최근 대화 로그 20건 (사용자, 시각, 질문, 응답)
SELECT u.id AS user_id, u.nickname, g.id AS game_id, m.seq,
       m.created_at, m.content AS question, m.reply AS answer
FROM game_messages m
JOIN games g ON g.id = m.game_id
JOIN users u ON u.id = g.user_id
ORDER BY m.created_at DESC
LIMIT 20;

-- 특정 사용자만 보려면 WHERE u.id = 3 을 넣는다
```

로컬에서는 `sqlite3 app.db`로 열어 실행한다.

**3) 서버 DB를 브라우저로 보기**

서버에 읽기 전용 sqlite-web이 준비돼 있다. 평소에는 꺼 두고, 볼 때만 켜서 SSH 터널로 본다. 순서는 [`deploy/README.md`의 "DB 다루기"](deploy/README.md#db-다루기)에 있다.

## 9. 서버 로그

서버 로그는 표준 출력에 JSON 한 줄씩 남는다 (`docker compose logs backend`). 같은 `request_id`로 한 요청의 흐름을 묶어 본다. 질문 한 번이 정상 처리되면 아래 네 줄이 남는다.

```json
{"ts": "2026-12-20T18:38:31+09:00", "level": "INFO", "event": "request_received", "request_id": "03ad...", "user_id": 4, "game_id": 4}
{"ts": "2026-12-20T18:38:33+09:00", "level": "INFO", "event": "ai_call_start", "request_id": "03ad...", "user_id": 4, "game_id": 4, "model": "gpt-5.4-mini", "attempt": 1}
{"ts": "2026-12-20T18:38:35+09:00", "level": "INFO", "event": "ai_call_success", "request_id": "03ad...", "user_id": 4, "game_id": 4, "model": "gpt-5.4-mini", "attempt": 1, "latency_ms": 2255, "intent": "question", "reply": "YES"}
{"ts": "2026-12-20T18:38:35+09:00", "level": "INFO", "event": "db_save_success", "request_id": "03ad...", "user_id": 4, "game_id": 4, "seq": 1}
```

| 이벤트 | 남는 때 |
|---|---|
| `request_received` | 질문·정답 입력 요청을 받았을 때 |
| `ai_call_start`, `ai_call_success`, `ai_call_fail` | AI를 부를 때와 그 결과 |
| `db_save_success` | 문답을 DB에 저장했을 때 |
| `db_save_fail` | 저장에 실패했을 때 |
| `db_save_skipped` | 같은 요청이 이미 저장돼 있어 저장을 건너뛰었을 때 |

모든 응답에는 `X-Request-ID` 헤더가 붙고, 에러 응답 본문의 `request_id`와 값이 같다. 화면에서 본 오류를 이 값으로 서버 로그에서 찾는다.

AI 호출 기록은 판단 근거까지 포함해 날짜별 파일(`<AI_CALL_LOG_DIR>/<YYYY-MM-DD>.jsonl`)에도 남는다. 형식은 [`docs/prompt-spec.md`](docs/prompt-spec.md) 8장에 있다.

## 10. 협업 방식

- 브랜치: `main`(제출본), `develop`(기능이 모이는 곳), `feature/CM71-<번호>-<설명>`(작업 하나에 브랜치 하나).
- 커밋: `<종류>: CM71-<번호> <내용>`.
- 머지: `develop`으로 PR을 열고 리뷰 후 merge commit으로 합친다. squash는 쓰지 않는다.
- 작업 관리: Jira 프로젝트 `CM71`. 작업 키를 브랜치, 커밋, PR에 적는다.

자세한 규칙은 [`docs/git-strategy.md`](docs/git-strategy.md), [`docs/jira-rules.md`](docs/jira-rules.md)에 있다.

## 11. 팀 구성과 개인별 작업

| 이름 | GitHub | 역할 |
|---|---|---|
| 신윤식 | Yoonsik-Shin | PM, 인프라 |
| 김병현 | rlaqudgus | 백엔드: 인증, 공통, 초기 데이터 |
| 최정윤 | Jeong-Yun-Choi | 백엔드: 게임 |
| 이아인 | leeaain2025 | AI 엔지니어링 |
| 이나현 | Rara-rookie | 프론트엔드 |

**신윤식**

- 저장소 기본 설정, Git 전략, Jira 규칙, 요구사항 분석, API 명세 작성과 회의 결정 반영 (PR #2~#5, #13, #14, #33)
- 백엔드 Dockerfile과 compose, 오라클 VM 배포, Cloudflare Tunnel, CORS (PR #26)
- 프론트를 Cloudflare Pages에 올리는 GitHub Actions (PR #25)
- 예상 못 한 예외의 500 공통 응답, 비밀번호 해시 동시 실행 제한 (PR #27~#29)
- 컨테이너 로그 크기 제한, DB 매일 백업, 읽기 전용 DB 보기 도구 (PR #30~#32)
- README 작성, API 명세와 `.env.example` 갱신 (PR #38, #46)
- 문제 해결 기록 문서 (PR #50)
- 배포 후 문서 갱신: 13·14번 API, 이전 문답 전달, `main` 기준 배포 (PR #54)
- 관리자 화면에 AI 판단 근거와 실패 사유 표시, AI 호출 로그에 실패 사유 `detail` 저장 (PR #56)
- 요구사항 구현 체크리스트 문서

**김병현**

- 게임 규칙 문서, 정답 단어 200개 (PR #10)
- 백엔드 기본 구조, 환경 설정과 DB 연결, `users`·`categories`·`words` 모델, seed (PR #19)
- 회원가입·로그인·내 정보 API, JWT, Argon2 비밀번호 해시, `get_current_user`와 관리자 확인, 공통 에러 응답 (PR #20)
- 관리자 사용자 목록·게임 기록 API (PR #41)
- 모든 응답의 `X-Request-ID` 헤더와 에러 본문 `request_id` (PR #43)
- 관리자 게임 상세(AI 판단 근거 포함)·AI 호출 로그 API (PR #52)

**최정윤**

- `games`·`game_messages` 모델 (PR #21)
- 게임 시작 API, 카테고리 목록 API와 테스트 (PR #23)
- 질문·정답 입력과 중복 차감 방지 (PR #35), 게임 상세·포기 (PR #36), 게임 목록·전적 (PR #37)
- 요청·저장 서버 로그, 중복 요청과 저장 실패 로그 구분 (PR #35, #42)
- 같은 게임의 이전 문답을 AI에 전달 (PR #48)

**이아인**

- 프롬프트와 응답 JSON 명세 (PR #15)
- AI 호출 코드(`answer_turn`), 응답 검증과 재시도, 프롬프트 테스트 스크립트, AI 호출 로그 파일과 서버 로그 (PR #18)
- Gemini 클라이언트, AI 환경 변수 정리 (PR #12, #17, #24)
- 관리자 AI 호출 로그의 커서 페이지네이션 설계와 커서 조회 함수 (PR #44)
- 이전 문답을 넣기 전후의 판정 비교와 프롬프트 반영 (PR #49)
- `confidence`가 글자로 와도 받도록 응답 검증 수정 (PR #51)

**이나현**

- 화면 디자인 프로토타입 (PR #9)
- Flutter 화면 전체: 회원가입·로그인, 카테고리 선택, 게임판, 결과, 기록·전적, 관리자 화면. 팀 API 연동 모드, 프론트 테스트 환경 (PR #22)
- 관리자 AI 호출 로그 더 보기 (PR #34)
- 전적 조회 경로 수정, 사용자·관리자 게임 기록 필터 (PR #39)
- macOS 빌드 워크플로 (PR #40)
- 질문 전송 후 입력칸 포커스 복원, 결과 화면 버튼 간격, 관리자 AI 호출 로그 20건씩 조회 (PR #58)

## 12. 팀 문서

| 문서 | 내용 |
|---|---|
| [API 명세](docs/api-spec.md) | 주소, 요청·응답, 에러 코드, AI 함수 계약, 테이블 |
| [게임 규칙](docs/game-rules.md) | 판정 기준, 답변 기준, 차감, 정답 유출 막기 |
| [프롬프트 명세](docs/prompt-spec.md) | 시스템 프롬프트, AI 응답 JSON, AI 호출 로그 |
| [요구사항 분석](docs/requirements.md) | 과제 요구사항 18개와 담당, 확인 방법 |
| [요구사항 체크리스트](docs/requirements-checklist.md) | 과제 명세 항목별 구현 확인 (2026-12-21 점검) |
| [Git 전략](docs/git-strategy.md) | 브랜치, 커밋 메시지, PR·merge 규칙 |
| [Jira 사용 규칙](docs/jira-rules.md) | 에픽·작업 구조, 상태, 산출물 남기는 법 |
| [서버 배포](deploy/README.md) | 서버 구성, 배포 명령, DB 백업·복원·보기 |
| [문제 해결 기록](docs/troubleshooting.md) | 겪은 문제의 증상, 로그, 원인, 해결 |
