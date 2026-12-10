# API 명세 (1차)

> Jira: CM71-22 · 작성: 신윤식 · 상태: 초안 (팀 확인 전)
> 근거: 12/9 회의록, CM71-18 게임 규칙(김병현), CM71-26 화면별 필요 데이터(이나현), CM71-28 로그인 방식(김병현), CM71-40 댓글,
> GitHub PR #9 (화면 프로토타입 PDF), PR #10 (`docs/game-rules.md`, `app/data/words.json`), PR #12 (`.env.example`의 `AI_PROVIDER`)

이 문서는 프론트(Flutter)와 백엔드가 같은 약속으로 개발하기 위한 API 목록이다.
백엔드는 이 문서대로 스켈레톤(빈 함수 + 예시 응답)을 먼저 만들고, 프론트는 예시 응답으로 목 데이터를 만든다.

## 0. 12/9 회의 결정 중 API에 영향 주는 것

| 결정 | API 반영 |
|---|---|
| 사용자가 질문하고 AI가 답하는 스무고개 | 게임 API 6개 |
| 정답은 고정 단어 목록 (동물, 음식) | 카테고리 조회 API, `words` 테이블 |
| A안: 입력창 하나, 질문인지 정답 시도인지 LLM이 판단 | 질문·정답 모두 `POST /api/games/{id}/messages` 하나로 |
| 답은 예 / 아니오 / 답변 불가 3가지. 답변 불가도 1회 차감 | `reply` 값 3가지 + 정답 |
| LLM 판단 근거는 내부 로그로만 | 사용자 응답에는 없음. `ai_call_logs.reason`에 저장 |
| 로그인은 Bearer JWT | 로그인 응답에 `access_token`. 이후 요청은 `Authorization: Bearer <토큰>` |
| 회원가입은 이메일·비밀번호·닉네임. 탈퇴, 비밀번호 찾기 없음 | 인증 API 3개 |
| 관리자 페이지는 게임 기록·채팅 로그 확인만 | 관리자 API 4개, 모두 조회만 |
| AI 파트는 질문을 받아 완성된 답을 돌려주는 함수로 | 6장 내부 함수 계약 |

## 1. 공통 규칙

- 주소는 모두 `/api`로 시작한다.
- 요청·응답 본문은 JSON, 필드 이름은 `snake_case`.
- 시각은 ISO 8601 문자열. 예: `"2026-12-10T19:30:00+09:00"`
- 로그인이 필요한 API는 헤더에 `Authorization: Bearer <access_token>`를 넣는다. 없거나 만료되면 401.
- 모든 응답 헤더에 `X-Request-ID`를 넣는다. 서버 로그의 `request_id`와 같은 값이라 오류를 찾을 때 쓴다.

### 에러 응답

모든 에러는 같은 모양이다.

```json
{ "code": "GAME_ENDED", "message": "이미 끝난 게임입니다.", "request_id": "b1f2..." }
```

| HTTP | code | 언제 |
|---|---|---|
| 400 | `VALIDATION_ERROR` | 입력 형식이 틀림 (빈 질문, 너무 긴 질문, 이메일 형식 등) |
| 401 | `UNAUTHORIZED` | 토큰이 없거나 만료됨 |
| 401 | `INVALID_CREDENTIALS` | 로그인 시 이메일·비밀번호가 틀림 |
| 403 | `FORBIDDEN` | 일반 계정으로 관리자 API 호출 |
| 404 | `NOT_FOUND` | 없는 게임, 또는 남의 게임 |
| 409 | `EMAIL_TAKEN` | 이미 가입된 이메일 |
| 409 | `GAME_ENDED` | 끝난 게임에 질문하거나 포기 |
| 502 | `AI_ERROR` | AI 호출 실패, 또는 AI 응답 형식이 틀림 (1회 재시도 후). game-rules.md의 `AI_FAILED`, `AI_BAD_RESPONSE`를 하나로 합침 |
| 504 | `AI_TIMEOUT` | AI 응답 시간 초과 (10초) |

- FastAPI는 입력 검증 실패를 기본으로 422로 보낸다. 위 표처럼 400 + `VALIDATION_ERROR`로 바꿔서 보낸다.
- AI 오류(502, 504)일 때는 횟수를 차감하지 않는다. 프론트는 안내 문구와 다시 보내기 버튼을 보여 준다.

### 입력 제한 (REQ-10)

| 값 | 제한 |
|---|---|
| `email` | 이메일 형식, 최대 100자 |
| `password` | 8자 이상 64자 이하 |
| `nickname` | 2자 이상 12자 이하 |
| 질문 `content` | 앞뒤 공백 제거 후 1자 이상 100자 이하 |

## 2. API 목록

| # | 파트 | API | 로그인 | 화면 |
|---|---|---|---|---|
| 1 | 인증 | `POST /api/auth/signup` | - | 회원가입 |
| 2 | 인증 | `POST /api/auth/login` | - | 로그인 |
| 3 | 인증 | `GET /api/auth/me` | 필요 | 공통 상단 |
| 4 | 게임 | `GET /api/categories` | 필요 | 카테고리 선택 |
| 5 | 게임 | `POST /api/games` | 필요 | 카테고리 선택 → 게임판 |
| 6 | 게임 | `POST /api/games/{game_id}/messages` | 필요 | 게임판 |
| 7 | 게임 | `POST /api/games/{game_id}/give-up` | 필요 | 게임판 → 결과 |
| 8 | 게임 | `GET /api/games/{game_id}` | 필요 | 게임판 새로고침, 대화 내역 |
| 9 | 게임 | `GET /api/games` | 필요 | 내 기록 |
| 10 | 게임 | `GET /api/games/stats` | 필요 | 내 기록 (전적) |
| 11 | 관리자 | `GET /api/admin/users` | 관리자 | 관리자: 사용자 목록 |
| 12 | 관리자 | `GET /api/admin/games` | 관리자 | 관리자: 게임 기록 |
| 13 | 관리자 | `GET /api/admin/games/{game_id}` | 관리자 | 관리자: 채팅 로그 |
| 14 | 관리자 | `GET /api/admin/logs` | 관리자 | 관리자: AI 호출 로그 |
| 15 | 공통 | `GET /api/health` | - | 없음 (배포 확인용) |

담당: 1~3, 11 김병현 · 4~10, 12~13 최정윤 · 14 이아인 + 최정윤 · 15 신윤식

## 3. 인증

### 1. `POST /api/auth/signup`

```json
// 요청
{ "email": "user@example.com", "password": "password123", "nickname": "기린박사" }

// 201
{ "id": 1, "email": "user@example.com", "nickname": "기린박사", "role": "user", "created_at": "2026-12-10T19:30:00+09:00" }
```

에러: 400 `VALIDATION_ERROR`, 409 `EMAIL_TAKEN`

가입 후 자동 로그인은 하지 않는다. 프론트는 로그인 화면으로 보낸다.

### 2. `POST /api/auth/login`

```json
// 요청
{ "email": "user@example.com", "password": "password123" }

// 200
{
  "access_token": "eyJhbGciOi...",
  "token_type": "bearer",
  "user": { "id": 1, "email": "user@example.com", "nickname": "기린박사", "role": "user" }
}
```

에러: 401 `INVALID_CREDENTIALS` (이메일이 없을 때와 비밀번호가 틀릴 때 같은 응답)

- 토큰 만료: 24시간 (제안)
- 로그아웃 API는 두지 않는다. JWT는 서버에 저장하지 않으므로 프론트가 저장한 토큰을 지우면 로그아웃이다.
- `/docs`의 Authorize 버튼으로도 테스트할 수 있게 FastAPI 공식 튜토리얼 방식(OAuth2PasswordBearer)을 따른다. 이때 `/docs`용 폼 로그인은 `username` 칸에 이메일을 넣는다.

### 3. `GET /api/auth/me`

```json
// 200
{ "id": 1, "email": "user@example.com", "nickname": "기린박사", "role": "user" }
```

에러: 401 `UNAUTHORIZED`

`role`이 `admin`이면 프론트는 관리자 메뉴를 보여 준다.

## 4. 게임

### 게임 상태

| `status` | 뜻 | `answer` 공개 |
|---|---|---|
| `in_progress` | 진행 중 | 안 함 (`null`) |
| `success` | 정답을 맞힘 | 함 |
| `failed` | 20회를 다 씀 | 함 |
| `given_up` | 포기 | 함 |

- 정답(`answer`)은 게임이 끝났을 때만 응답에 넣는다. 진행 중에는 모든 API에서 `null`.
- `used_count`: 차감된 횟수. `remaining_count = max_count - used_count`
- 진행 중인 게임이 있어도 새 게임을 시작할 수 있다 (8장 확인 필요 1번).

### 4. `GET /api/categories`

```json
// 200
[
  { "code": "animal", "name": "동물", "description": "살아 있는 생물을 맞혀보세요." },
  { "code": "food", "name": "음식", "description": "먹을 수 있는 것을 맞혀보세요." }
]
```

카테고리는 DB(`categories`)에서 읽는다. 나중에 카테고리를 늘려도 프론트를 고치지 않아도 된다.

### 5. `POST /api/games`

```json
// 요청
{ "category": "animal" }

// 201
{
  "id": 12,
  "category": { "code": "animal", "name": "동물" },
  "status": "in_progress",
  "used_count": 0,
  "max_count": 20,
  "remaining_count": 20,
  "answer": null,
  "started_at": "2026-12-10T19:30:00+09:00",
  "ended_at": null
}
```

에러: 400 `VALIDATION_ERROR` (없는 카테고리)

서버가 그 카테고리의 단어 목록에서 정답을 무작위로 하나 골라 저장한다. AI를 부르지 않는다.

### 6. `POST /api/games/{game_id}/messages`

질문과 정답 시도를 모두 여기로 보낸다. 질문인지 정답 시도인지는 서버(AI)가 판단한다.

```json
// 요청 헤더 (선택)
Idempotency-Key: 3f6c2a9e-8b1d-4c3e-9f7a-2d5e1b0c4a88

// 요청
{ "content": "다리가 네 개야?" }

// 200: 일반 질문
{
  "message": {
    "seq": 3,
    "content": "다리가 네 개야?",
    "kind": "question",
    "reply": "YES",
    "reply_text": "예",
    "created_at": "2026-12-10T19:31:10+09:00"
  },
  "game": { "id": 12, "status": "in_progress", "used_count": 3, "max_count": 20, "remaining_count": 17, "answer": null, "ended_at": null }
}

// 200: 정답을 맞힘
{
  "message": { "seq": 8, "content": "기린이야?", "kind": "guess", "reply": "CORRECT", "reply_text": "정답입니다!", "created_at": "..." },
  "game": { "id": 12, "status": "success", "used_count": 8, "max_count": 20, "remaining_count": 12, "answer": "기린", "ended_at": "..." }
}

// 200: 20번째 입력에서 정답을 맞힘 (성공이 우선)
{
  "message": { "seq": 20, "content": "기린이야?", "kind": "guess", "reply": "CORRECT", "reply_text": "정답입니다!", "created_at": "..." },
  "game": { "id": 12, "status": "success", "used_count": 20, "max_count": 20, "remaining_count": 0, "answer": "기린", "ended_at": "..." }
}
```

`reply` 값

| `reply` | `reply_text` | 차감 |
|---|---|---|
| `YES` | 예 | 1회 |
| `NO` | 아니오 | 1회 |
| `UNANSWERABLE` | 예/아니오로 답변할 수 없는 질문입니다 | 1회 |
| `CORRECT` | 정답입니다! | 1회 |

- 틀린 정답 시도는 `kind: "guess"`, `reply: "NO"`로 온다. 1회 차감.
- 정상 처리된 입력은 정답 여부와 관계없이 1회 차감한다.
- 20번째 입력이 정답이면 `success`다 (`used_count: 20`, `remaining_count: 0`). 20번째 입력이 오답이나 답변 불가면 그 응답에서 `status`가 `failed`로 바뀌고 `answer`가 공개된다.
- 프론트는 `game.status`가 `in_progress`가 아니면 결과 화면으로 넘어간다. 결과 화면 전용 API는 없다.

에러: 400 `VALIDATION_ERROR`, 404 `NOT_FOUND`, 409 `GAME_ENDED`, 502 `AI_ERROR`, 504 `AI_TIMEOUT`

AI 오류일 때는 질문을 게임 기록에 남기지 않고, 횟수도 그대로다. 실패 기록은 `ai_call_logs`에만 남는다.

#### 재시도와 중복 차감 방지 (`Idempotency-Key`)

응답을 못 받고 같은 질문을 다시 보낼 때 2번 차감되지 않게 한다. 예: 서버는 저장·차감했는데 네트워크가 끊긴 경우, 보내기 버튼을 두 번 누른 경우.

- 프론트는 질문마다 새 UUID를 만들어 `Idempotency-Key` 헤더로 보낸다. 같은 질문을 다시 시도할 때는 같은 키를 보낸다.
- 서버는 `game_messages`에서 (`game_id`, `idempotency_key`)를 찾는다.
  - 이미 저장돼 있으면: AI를 부르지 않고 저장된 `message`와 현재 `game`을 200으로 돌려준다. 차감하지 않는다.
  - 없으면 (처음이거나, 앞선 시도가 AI 오류로 저장되지 않았으면): 처음 온 것처럼 처리한다.
- 헤더가 없으면 매번 새 입력으로 처리한다.
- 프론트는 응답을 기다리는 동안 보내기 버튼을 막는다.

### 7. `POST /api/games/{game_id}/give-up`

```json
// 200
{ "id": 12, "status": "given_up", "used_count": 5, "max_count": 20, "remaining_count": 15, "answer": "기린", "ended_at": "..." }
```

에러: 404 `NOT_FOUND`, 409 `GAME_ENDED`

### 8. `GET /api/games/{game_id}`

게임판 새로고침과 끝난 게임의 대화 내역에 같이 쓴다.

```json
// 200
{
  "id": 12,
  "category": { "code": "animal", "name": "동물" },
  "status": "success",
  "used_count": 8,
  "max_count": 20,
  "remaining_count": 12,
  "answer": "기린",
  "started_at": "...",
  "ended_at": "...",
  "messages": [
    { "seq": 1, "content": "포유류야?", "kind": "question", "reply": "YES", "reply_text": "예", "created_at": "..." }
  ]
}
```

에러: 404 `NOT_FOUND` (없거나 남의 게임)

### 9. `GET /api/games`

쿼리: `status` (선택), `limit` (기본 20), `offset` (기본 0)

```json
// 200
{
  "total": 31,
  "items": [
    { "id": 12, "category": { "code": "animal", "name": "동물" }, "status": "success", "used_count": 8, "max_count": 20, "answer": "기린", "started_at": "...", "ended_at": "..." }
  ]
}
```

최근에 시작한 게임부터. 진행 중인 게임은 `answer`가 `null`.

### 10. `GET /api/games/stats`

```json
// 200
{ "total": 31, "success": 18, "failed": 9, "given_up": 4, "in_progress": 0, "success_rate": 0.58 }
```

`success_rate = success / (success + failed + given_up)`. 끝난 게임이 없으면 0.

## 5. 관리자

모두 조회만 한다. 일반 계정은 403 `FORBIDDEN`.

### 11. `GET /api/admin/users`

```json
// 200
{ "total": 5, "items": [ { "id": 1, "email": "user@example.com", "nickname": "기린박사", "role": "user", "created_at": "...", "game_count": 31 } ] }
```

게임 기록을 사용자별로 걸러 보기 위한 목록이다. 수정·삭제 기능은 없다.

프로토타입의 사용자 상세 화면 위쪽(닉네임, 이메일, 역할)은 이 목록에서 고른 항목을 그대로 쓴다. 상세 화면을 새로고침해도 보여야 하면 `GET /api/admin/users/{user_id}`를 추가한다 (8장 확인 필요).

### 12. `GET /api/admin/games`

쿼리: `user_id`, `status`, `limit`, `offset` (모두 선택)

응답은 9번과 같고, 항목마다 `user: { id, nickname }`이 붙는다. 진행 중인 게임도 `answer`를 보여 준다.

### 13. `GET /api/admin/games/{game_id}`

응답은 8번과 같고 `user`가 붙는다. 사용자 화면에는 없는 AI 판단 근거를 메시지마다 함께 보여 줄지는 8장 확인 필요 3번.

### 14. `GET /api/admin/logs`

쿼리: `user_id`, `game_id`, `status`, `limit`, `offset` (모두 선택)

```json
// 200
{
  "total": 120,
  "items": [
    {
      "request_id": "b1f2...",
      "user_id": 1,
      "game_id": 12,
      "model": "모델 이름",
      "status": "success",
      "latency_ms": 840,
      "error_code": null,
      "intent": "question",
      "confidence": 0.92,
      "reason": "기린은 다리가 4개인 포유류",
      "created_at": "..."
    }
  ]
}
```

## 6. AI 파트 내부 함수 계약

AI 파트(이아인)는 HTTP API가 아니라 백엔드가 부르는 함수를 만든다. 백엔드는 이 함수의 결과로 저장·차감·종료를 처리한다.

```python
def answer_turn(
    category: str,          # "동물"
    answer: str,            # "기린"
    aliases: list[str],     # 정답으로 인정할 동의어
    history: list[dict],    # 이번 게임의 이전 문답 [{"content": "...", "reply": "YES"}], 최대 20개
    user_input: str,        # 이번 입력
    request_id: str,        # 로그용
) -> dict:
    # 성공 시
    return {
        "intent": "question",     # "question" | "guess"
        "reply": "YES",           # "YES" | "NO" | "UNANSWERABLE"
        "is_correct": False,      # intent가 guess이고 정답이면 True
        "confidence": 0.92,       # 의도 판단 확률
        "reason": "...",          # 판단 근거. 사용자에게 보내지 않고 로그에만 저장
        "model": "...",
        "latency_ms": 840,
    }
    # 실패 시 예외: AITimeoutError (10초), AIError (호출 실패, 형식 오류 1회 재시도 후)
```

- `.env`의 `AI_PROVIDER=mock`이면 키 없이 가짜 결과를 돌려준다 (PR #12). 백엔드·프론트는 AI 파트가 끝나기 전에도 mock으로 전체 흐름을 테스트할 수 있다.

백엔드 처리 순서 (6번 API)

1. 입력 검증, 본인 게임인지 확인
2. `Idempotency-Key`가 있고 이미 저장된 키면 저장된 결과를 그대로 응답하고 끝 (차감 없음)
3. 게임이 진행 중인지 확인. 끝났으면 409 `GAME_ENDED`
4. `answer_turn` 호출. 예외면 저장·차감 없이 502/504
5. `used_count + 1` (정답 여부와 관계없이)
6. `is_correct`면 `reply = CORRECT`, 게임 `success`. 아니고 `used_count`가 20이면 게임 `failed`
7. `game_messages`에 저장 (`idempotency_key` 포함), `ai_call_logs`에 저장
8. 응답

## 7. 저장할 데이터 (테이블 6개)

SQLite와 PostgreSQL 둘 다 돌아가도록 두 DB에 공통으로 있는 타입만 쓴다.

| 테이블 | 칸 | 담당 |
|---|---|---|
| `users` | id, email (unique), password_hash, nickname, role (`user`/`admin`), created_at | 김병현 |
| `categories` | id, code (unique), name, description | 최정윤 |
| `words` | id, category_id, word, aliases (JSON 문자열), level (쉬움/보통/어려움), is_active | 최정윤 |
| `games` | id, user_id, category_id, word_id, status, used_count, max_count (20), started_at, ended_at | 최정윤 |
| `game_messages` | id, game_id, seq, content, kind (`question`/`guess`), reply, idempotency_key (선택, `game_id`와 함께 unique), created_at | 최정윤 |
| `ai_call_logs` | id, request_id, user_id, game_id, model, status (`success`/`timeout`/`error`), latency_ms, error_code, intent, confidence, reason, created_at | 이아인 |

- 정답 단어는 `games.word_id`로 연결한다. 끝난 게임만 `words.word`를 응답에 넣는다.
- 단어는 `app/data/words.json`(PR #10, 동물 100 + 음식 100, `word`·`aliases`·`level`)으로 관리하고, 서버를 처음 띄울 때 DB에 넣는다.
- 기존 초안의 `chats`, `chat_messages`는 `games`, `game_messages`로 바뀐다. 게임 한 판이 대화 하나다.

### 서버 로그 이벤트 (REQ-08)

`request_received`, `game_started`, `ai_call_start`, `ai_call_success`, `ai_call_fail`, `db_save_success`, `db_save_fail`, `game_ended`

모든 줄에 `request_id`, `user_id`, `game_id`를 넣는다. 형식(key=value 또는 JSON)은 CM71-38에서 정한다.

## 8. 팀 확인 필요

- [ ] 1. 진행 중인 게임이 있을 때 새 게임 시작: 그냥 허용(지금 초안) vs 409로 막고 이어서 하기
- [ ] 2. 정답 판정: LLM 의도 판단만 쓸지, CM71-18의 서버 판정 함수(정답·동의어 비교)로 한 번 더 확인할지
- [ ] 3. 관리자 화면에 AI 판단 근거(`reason`)를 보여 줄지, 서버 로그에만 둘지
- [ ] 4. 단어 수: PR #10의 `words.json`은 카테고리마다 100개(총 200개). 회의록의 "100개"와 같은 뜻인지 확인
- [ ] 5. 토큰 만료 시간 24시간 동의
- [ ] 6. 입력 제한 값(닉네임 2~12자, 질문 100자) 동의
- [ ] 7. PR #10 `docs/game-rules.md`를 회의 결정에 맞게 고치기 (애매해요·질문불가를 "답변 불가"로 통합하고 차감, 정답 판정은 A안 + LLM 의도 판단, 프롬프트 응답 형식)
- [ ] 8. 각 담당자: 자기 API의 요청·응답 예시가 구현과 맞는지
- [ ] 9. 정답을 맞힌 입력의 화면 표시: 프로토타입은 "AI · 예", 명세는 `reply: CORRECT`, `reply_text: "정답입니다!"`
- [ ] 10. 관리자 사용자 상세 새로고침용 `GET /api/admin/users/{user_id}` 추가 여부
- [ ] 11. 관리자 채팅 로그(게임별 문답) 화면: 회의 범위에는 있고 프로토타입에는 없음

## 화면 프로토타입(PR #9) 대조

| 화면 (PDF 쪽) | 화면에 필요한 값 | API | 결과 |
|---|---|---|---|
| 로그인 (27) | 이메일, 비밀번호 | 2 | 맞음. 안내 문구 "예 · 아니오 · 애매해요"는 회의 결정에 맞게 바꿔야 함 |
| 회원가입 (26) | 이메일, 닉네임, 비밀번호 | 1 | 맞음 |
| 카테고리 선택 (25) | 카테고리 이름, 설명 | 4, 5 | `description` 추가함. 프로토타입은 동물·사물·음식·직업 4개, 단어 목록은 동물·음식 2개 |
| 게임판 (8~11, 21~24) | 카테고리, 남은 질문 17 / 20, 문답 목록, 포기 확인 | 6, 7, 8 | 맞음. 문답에 "AI · 애매해요"가 있음. "답변 불가"로 바꿔야 함 |
| 시간 초과 (9, 22) | "질문 횟수는 그대로예요", 다시 시도 | 6의 504 | 맞음. 다시 시도는 같은 `content`를 다시 보냄 |
| 결과: 성공·실패·포기 (18~20) | 결과, 공개된 정답, 사용한 질문 n / 20, 한 판 더 | 6, 7 응답의 `game` | 맞음. "한 판 더"는 같은 `category`로 5번 호출 |
| 내 기록과 전적 (7, 17) | 전체·성공·실패·포기 수, 종료 시각, 카테고리, 결과, n / 20, 정답 | 9, 10 | 목록 항목에 `max_count` 추가함 |
| 대화 내역 (4~6, 12~14) | 카테고리, 종료 시각, 결과, n / 20, 정답, 순서·질문·AI 답변 | 8 | 맞음. 정답 맞힌 줄이 "예"로 표시됨 (확인 필요 9번) |
| 관리자: 사용자 목록 (16) | 닉네임, 이메일, 역할, 가입일, 기록 있음 여부 | 11 | 맞음 (`game_count`) |
| 관리자: 사용자 상세 (15) | 사용자 정보, 게임 기록(게임 번호, 카테고리, 결과, n / 20, 정답), AI 호출 로그(요청, 게임, 상태, 응답 시간, 오류 코드) | 11, 12, 14 | 맞음. 새로고침 대응은 확인 필요 10번 |
| 관리자: 채팅 로그 | 프로토타입에 없음 | 13 | 확인 필요 11번 |

## 기존 초안(CM71-22)에서 바뀐 것

| 기존 | 바뀐 것 | 이유 |
|---|---|---|
| `POST /api/auth/logout` | 삭제 | JWT라 서버에서 할 일이 없음 |
| chat API 5개 (`/api/chats...`) | 게임 API 7개 (`/api/categories`, `/api/games...`) | 주제가 AI 스무고개로 정해짐 |
| `GET /api/admin/logs`만 | 관리자 게임 기록·채팅 로그 API 추가 | 관리자 범위: 게임 기록, 채팅 로그 확인 |
| 에러 코드에 `code`, `message` | `request_id` 추가, 게임 관련 409 추가 | 오류 추적, 끝난 게임 처리 |
| 테이블 4개 | 6개 (`categories`, `words`, `games`, `game_messages` 추가, `chats` 계열 삭제) | 고정 단어 목록, 게임 기록 |
| 없음 | `GET /api/health` | Docker·배포 확인용 |
