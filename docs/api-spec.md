# API 명세

> Jira: CM71-22 · 작성: 신윤식 · 상태: 초안 (PR #13 리뷰 반영)
> 관련: 게임 규칙 [`docs/game-rules.md`](game-rules.md) (CM71-40), 화면 프로토타입 (CM71-42)

이 문서는 프론트(Flutter), 백엔드, AI 파트가 **무엇을 주고받는지**만 정한다. 주소, 요청·응답, 에러 코드, AI 함수 계약, 테이블.
게임이 어떻게 돌아가는지(판정 기준, 답변 기준, 차감, 프롬프트)는 [`game-rules.md`](game-rules.md)에만 쓴다. 이 문서는 그 장을 가리킨다.

백엔드는 이 문서대로 스켈레톤(빈 함수 + 예시 응답)을 먼저 만들고, 프론트는 예시 응답으로 목 데이터를 만든다.

## 1. 공통 규칙

- 주소는 모두 `/api`로 시작한다.
- 요청·응답 본문은 JSON, 필드 이름은 `snake_case`.
- 시각은 ISO 8601 문자열. 예: `"2026-12-10T19:30:00+09:00"`
- 응답 필드는 **항상 보낸다.** 값이 없으면 빼지 않고 `null`을 넣는다 (`answer`, `ended_at`, `error_code` 등). 프론트 모델이 필드 유무로 분기하지 않아도 된다.
- 로그인이 필요한 API는 헤더에 `Authorization: Bearer <access_token>`를 넣는다. 없거나 만료되면 401.
- 모든 응답 헤더에 `X-Request-ID`를 넣는다. 서버 로그의 `request_id`와 같은 값이라 오류를 찾을 때 쓴다.

### 목록 API 페이지네이션

목록을 돌려주는 API(9, 11, 12, 14번)는 모두 같은 방식이다.

- 쿼리: `limit` (기본 20, 최대 100), `offset` (기본 0)
- 응답:

```json
{ "total": 31, "limit": 20, "offset": 0, "items": [ ... ] }
```

- `total`은 조건에 맞는 전체 개수다. 프론트는 `offset + limit < total`이면 다음 페이지가 있다고 본다.

### 에러 응답

모든 에러는 같은 모양이다.

```json
{ "code": "GAME_ENDED", "message": "이미 끝난 게임입니다.", "request_id": "b1f2..." }
```

| HTTP | code | 언제 |
|---|---|---|
| 400 | `VALIDATION_ERROR` | 입력 형식이 틀림 (빈 질문, 너무 긴 질문, 이메일 형식, 없는 카테고리 등) |
| 401 | `UNAUTHORIZED` | 토큰이 없거나 만료됨 |
| 401 | `INVALID_CREDENTIALS` | 로그인 시 이메일·비밀번호가 틀림 |
| 403 | `FORBIDDEN` | 일반 계정으로 관리자 API 호출 |
| 404 | `NOT_FOUND` | 없는 게임, 또는 남의 게임 |
| 409 | `EMAIL_TAKEN` | 이미 가입된 이메일 |
| 409 | `GAME_ENDED` | 끝난 게임에 입력하거나 포기 |
| 502 | `AI_ERROR` | AI 호출 실패, 또는 AI 응답 형식이 틀림 (1회 재시도 후) |
| 504 | `AI_TIMEOUT` | AI 응답 시간 초과 (10초) |

- FastAPI는 입력 검증 실패를 기본으로 422로 보낸다. 400 + `VALIDATION_ERROR`로 바꿔서 보낸다.
- 502, 504일 때 프론트는 안내 문구와 다시 시도 버튼을 보여 준다. 차감·기록 규칙은 [game-rules 6장](game-rules.md#6-ai-응답-형식).

### 입력 제한 (REQ-10)

| 값 | 제한 |
|---|---|
| `email` | 이메일 형식, 최대 100자 |
| `password` | 8자 이상 64자 이하 |
| `nickname` | 2자 이상 12자 이하 |
| 입력 `content` | 앞뒤 공백 제거 후 1자 이상 100자 이하 |

## 2. API 목록과 담당

| # | API | 로그인 | 화면 | 담당 |
|---|---|---|---|---|
| 1 | `POST /api/auth/signup` | - | 회원가입 | 김병현 |
| 2 | `POST /api/auth/login` | - | 로그인 | 김병현 |
| 3 | `GET /api/auth/me` | 필요 | 공통 상단 | 김병현 |
| 4 | `GET /api/categories` | 필요 | 카테고리 선택 | 최정윤 |
| 5 | `POST /api/games` | 필요 | 카테고리 선택 → 게임판 | 최정윤 |
| 6 | `POST /api/games/{game_id}/messages` | 필요 | 게임판 | 최정윤 (+ 이아인 `answer_turn`) |
| 7 | `POST /api/games/{game_id}/give-up` | 필요 | 게임판 → 결과 | 최정윤 |
| 8 | `GET /api/games/{game_id}` | 필요 | 게임판 새로고침, 대화 내역 | 최정윤 |
| 9 | `GET /api/games` | 필요 | 내 기록 | 최정윤 |
| 10 | `GET /api/me/stats` | 필요 | 내 기록 (전적) | 최정윤 |
| 11 | `GET /api/admin/users` | 관리자 | 관리자: 사용자 목록 | 김병현 |
| 12 | `GET /api/admin/games` | 관리자 | 관리자: 게임 기록 | 김병현 |
| 13 | `GET /api/admin/games/{game_id}` | 관리자 | 관리자: 채팅 로그 | 김병현 |
| 14 | `GET /api/admin/logs` | 관리자 | 관리자: AI 호출 로그 | 김병현 |
| 15 | `GET /api/health` | - | 없음 (배포 확인용) | 신윤식 |

### 파트별로 맡는 것

| 담당 | 맡는 것 |
|---|---|
| 김병현 (인증·공통) | 회원가입·로그인·JWT, `get_current_user`, 관리자 권한 확인(403). 공통 에러 응답, `request_id` 미들웨어, 422 → 400 변환. 관리자 API 11~14. 초기 데이터: `users`·`categories`·`words` 테이블, 단어 200개 목록(`app/data/words.json`), seed 스크립트 |
| 최정윤 (게임) | 게임 시작·입력·포기·조회·전적, 차감·종료 처리, `Idempotency-Key`, 게임 테이블 (`games`, `game_messages`) |
| 이아인 (AI) | `answer_turn` 함수 (6장): 의도 판단, 예·아니오·답변 불가 판단, 판단 근거, 형식 검증·재시도·타임아웃, `AI_PROVIDER=mock`. `ai_call_logs` 테이블과 저장 (AI 호출마다 1줄) |
| 이나현 (프론트) | 화면 전체, `reply` 코드 → 화면 문구, 토큰 저장, `Idempotency-Key` 생성·재시도, 응답 대기 중 보내기 버튼 잠금 |
| 신윤식 (인프라) | Docker, 배포·외부 URL, `/api/health`, `.env` 키 목록, 이 문서 관리 |

- 관리자 API는 김병현이 맡는다. 권한 확인이 인증 쪽 일이고, 게임 쪽(최정윤) 분량이 많기 때문이다.
- 관리자 게임 조회(12, 13번)는 최정윤의 게임 조회 함수를 가져다 쓴다 (사용자 조건만 뺌). 함수 이름·모양은 두 사람이 맞춘다.
- DB 담당 나눔 (재분배안, 12/12 회의에서 확정): 테이블 6개 중 5개가 게임 쪽에 몰려 있어 나눈다.
  - 김병현: `users`, `categories`, `words`, 단어 목록, seed. 게임 시작(5번)이 `words`를 쓰므로 `categories`·`words` 모델과 seed를 가장 먼저 넘긴다.
  - 이아인: `ai_call_logs`. 형식 오류 재시도는 `answer_turn` 안에서만 보이므로 호출 기록도 그 안에서 저장한다.
  - 최정윤: `games`, `game_messages`.

## 3. 인증

### 1. `POST /api/auth/signup`

```json
// 요청
{ "email": "user@example.com", "password": "password123", "nickname": "기린박사" }

// 201
{ "id": 1, "email": "user@example.com", "nickname": "기린박사", "role": "user", "created_at": "2026-12-10T19:30:00+09:00" }
```

에러: 400 `VALIDATION_ERROR`, 409 `EMAIL_TAKEN`

- 가입하면 항상 `role: "user"`다. 관리자 계정은 seed 스크립트로 만든다 (7장).
- 가입 후 자동 로그인은 하지 않는다. 프론트는 로그인 화면으로 보낸다.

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

토큰

- **access token 하나만** 쓴다. API를 부를 때 헤더에 붙이는 증표이고, 만료는 24시간이다.
- refresh token(access token이 만료됐을 때 새로 받기 위한 오래가는 증표)은 쓰지 않는다. 만료되면 401을 받고 다시 로그인한다.
- `token_type: "bearer"`는 토큰 종류가 아니라 헤더에 붙이는 방식 이름이다 (`Authorization: Bearer <토큰>`).
- 로그아웃 API는 없다. 서버는 토큰을 저장하지 않으므로 프론트가 저장한 토큰을 지우면 로그아웃이다.
- `/docs`의 Authorize 버튼으로도 테스트할 수 있게 FastAPI 공식 튜토리얼 방식(OAuth2PasswordBearer)을 따른다. 이때 `/docs`용 폼 로그인은 `username` 칸에 이메일을 넣는다.

프론트 저장 위치

- Flutter 웹: `shared_preferences` (브라우저 localStorage). XSS에 약하므로 사용자 입력을 HTML로 그리지 않는다.
- Flutter 앱(모바일·데스크톱)으로 낸다면: `flutter_secure_storage`.

### 3. `GET /api/auth/me`

```json
// 200
{ "id": 1, "email": "user@example.com", "nickname": "기린박사", "role": "user" }
```

에러: 401 `UNAUTHORIZED`

`role`이 `admin`이면 프론트는 관리자 메뉴를 보여 준다.

## 4. 게임

### 게임 상태 값

| `status` | 뜻 | `answer` |
|---|---|---|
| `in_progress` | 진행 중 | `null` |
| `success` | 정답을 맞힘 | 정답 단어 |
| `failed` | 20회를 다 씀 | 정답 단어 |
| `given_up` | 포기 | 정답 단어 |

- `answer`는 게임이 끝난 뒤에만 채운다. 진행 중에는 모든 사용자 API에서 `null`이다 ([game-rules 5장](game-rules.md#5-정답-유출-막기)).
- `used_count`: 차감된 횟수. `remaining_count = max_count - used_count`
- 언제 어떤 상태가 되는지는 [game-rules 3장](game-rules.md#3-정답-판정).

### 4. `GET /api/categories`

```json
// 200
[
  { "code": "animal", "name": "동물", "description": "살아 있는 생물을 맞혀보세요." },
  { "code": "food", "name": "음식", "description": "먹을 수 있는 것을 맞혀보세요." }
]
```

DB `categories` 테이블에서 읽는다. 카테고리를 늘려도 프론트는 고치지 않는다. 카테고리·단어를 넣는 방법은 7장 seed.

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

서버가 그 카테고리의 단어 중 하나를 무작위로 골라 `games.word_id`에 연결한다. AI를 부르지 않는다.

### 6. `POST /api/games/{game_id}/messages`

질문과 정답 시도를 모두 여기로 보낸다. 무엇인지는 AI가 판단한다 ([game-rules 3장](game-rules.md#3-정답-판정)).

```json
// 요청 헤더 (선택)
Idempotency-Key: 3f6c2a9e-8b1d-4c3e-9f7a-2d5e1b0c4a88

// 요청
{ "content": "다리가 네 개야?" }

// 200: 질문
{
  "message": { "seq": 3, "content": "다리가 네 개야?", "kind": "question", "reply": "YES", "created_at": "2026-12-10T19:31:10+09:00" },
  "game": { "id": 12, "status": "in_progress", "used_count": 3, "max_count": 20, "remaining_count": 17, "answer": null, "ended_at": null }
}

// 200: 정답을 맞힘
{
  "message": { "seq": 8, "content": "기린이야?", "kind": "guess", "reply": "CORRECT", "created_at": "..." },
  "game": { "id": 12, "status": "success", "used_count": 8, "max_count": 20, "remaining_count": 12, "answer": "기린", "ended_at": "..." }
}

// 200: 20번째 입력에서 정답을 맞힘 (성공이 우선)
{
  "message": { "seq": 20, "content": "기린이야?", "kind": "guess", "reply": "CORRECT", "created_at": "..." },
  "game": { "id": 12, "status": "success", "used_count": 20, "max_count": 20, "remaining_count": 0, "answer": "기린", "ended_at": "..." }
}

// 200: 20번째 입력이 정답이 아님
{
  "message": { "seq": 20, "content": "얼룩말이야?", "kind": "guess", "reply": "NO", "created_at": "..." },
  "game": { "id": 12, "status": "failed", "used_count": 20, "max_count": 20, "remaining_count": 0, "answer": "기린", "ended_at": "..." }
}
```

| 필드 | 값 |
|---|---|
| `kind` | `question` (질문) \| `guess` (정답 시도) |
| `reply` | `YES` \| `NO` \| `UNANSWERABLE` \| `CORRECT`. 틀린 정답 시도는 `NO` |

- 백엔드는 **코드만** 보낸다. "예", "답변 불가", "정답입니다!" 같은 화면 문구는 프론트가 `reply` 값으로 정한다.
- 차감, 20번째 입력, 답변 불가 규칙은 [game-rules 3·4장](game-rules.md#3-정답-판정).
- 프론트는 `game.status`가 `in_progress`가 아니면 결과 화면으로 넘어간다. 결과 화면 전용 API는 없다.

에러: 400 `VALIDATION_ERROR`, 404 `NOT_FOUND`, 409 `GAME_ENDED`, 502 `AI_ERROR`, 504 `AI_TIMEOUT`

#### 재시도와 중복 차감 방지 (`Idempotency-Key`)

응답을 못 받고 같은 입력을 다시 보낼 때 2번 차감되지 않게 한다. 예: 서버는 저장·차감했는데 네트워크가 끊긴 경우, 보내기 버튼을 두 번 누른 경우.

- 프론트는 입력마다 새 UUID를 만들어 `Idempotency-Key` 헤더로 보낸다. 같은 입력을 다시 시도할 때는 같은 키를 보낸다.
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

`PATCH /api/games/{game_id}` + `{"status": "given_up"}`도 가능하지만, 사용자가 바꿀 수 있는 상태가 "포기" 하나뿐이라 동작 이름이 드러나는 주소를 쓴다. 상태를 아무 값으로나 보낼 수 있는 것처럼 보이지 않고, 서버 검증도 단순하다.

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
    { "seq": 1, "content": "포유류야?", "kind": "question", "reply": "YES", "created_at": "..." }
  ]
}
```

에러: 404 `NOT_FOUND` (없거나 남의 게임)

### 9. `GET /api/games`

내 게임 전체를 **최근에 시작한 순**으로 페이지 단위로 준다 (1장 페이지네이션). 쿼리: `status` (선택), `limit`, `offset`

```json
// 200
{
  "total": 31,
  "limit": 20,
  "offset": 0,
  "items": [
    { "id": 12, "category": { "code": "animal", "name": "동물" }, "status": "success", "used_count": 8, "max_count": 20, "answer": "기린", "started_at": "...", "ended_at": "..." }
  ]
}
```

### 10. `GET /api/me/stats`

```json
// 200
{ "total": 31, "success": 18, "failed": 9, "given_up": 4, "in_progress": 0, "success_rate": 0.58 }
```

- `success_rate = success / (success + failed + given_up)`. 끝난 게임이 없으면 0.
- 목록(9번)이 페이지 단위라 프론트가 전체 성공·실패 수를 셀 수 없어서 따로 둔다.
- 주소를 `/api/games/stats`로 하면 `/api/games/{game_id}`와 겹쳐 "stats"를 게임 번호로 읽을 수 있다. 전적은 게임 하나가 아니라 "나"에 대한 값이라 `/api/me` 아래에 둔다.

## 5. 관리자

모두 조회만 한다. 수정·삭제 API는 없다. 일반 계정은 403 `FORBIDDEN`.

### 관리자가 볼 수 있는 범위

| 데이터 | 관리자 | 사용자 본인 |
|---|---|---|
| 사용자 목록 (이메일, 닉네임, 역할, 가입일) | 봄 | 자기 것만 (`/api/auth/me`) |
| 게임 기록·문답 | 모든 사용자 | 자기 것만 |
| 진행 중 게임의 정답 | 봄 | 안 봄 (`null`) |
| AI 호출 로그 (`latency_ms`, `error_code`, 판단 근거 `reason`) | 봄 | 안 봄 |
| 비밀번호 해시 | **안 봄. 어떤 API에서도 내려주지 않음** | 안 봄 |

### 11. `GET /api/admin/users`

쿼리: `limit`, `offset`

```json
// 200
{ "total": 5, "limit": 20, "offset": 0, "items": [ { "id": 1, "email": "user@example.com", "nickname": "기린박사", "role": "user", "created_at": "...", "game_count": 31 } ] }
```

### 12. `GET /api/admin/games`

쿼리: `user_id`, `status`, `limit`, `offset` (모두 선택)

응답은 9번과 같고, 항목마다 `user: { "id", "nickname" }`가 붙는다. 진행 중인 게임도 `answer`를 채운다.

### 13. `GET /api/admin/games/{game_id}`

응답은 8번과 같고 `user`가 붙는다. 메시지마다 AI 판단 근거를 붙인다.

```json
{ "seq": 1, "content": "포유류야?", "kind": "question", "reply": "YES", "reason": "기린은 포유류", "created_at": "..." }
```

### 14. `GET /api/admin/logs`

쿼리: `user_id`, `game_id`, `status`, `limit`, `offset` (모두 선택)

```json
// 200
{
  "total": 120,
  "limit": 20,
  "offset": 0,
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

AI 파트(이아인)는 HTTP API가 아니라 백엔드가 부르는 함수를 만든다. 무엇을 어떻게 판단하는지는 [game-rules 3·4·7장](game-rules.md#7-시스템-프롬프트), 여기서는 주고받는 모양만 정한다.

```python
def answer_turn(
    category: str,          # "동물"
    answer: str,            # "기린"
    aliases: list[str],     # 정답으로 인정할 동의어
    history: list[dict],    # 이번 게임의 이전 문답 [{"content": "...", "reply": "YES"}], 최대 20개
    user_input: str,        # 이번 입력
    request_id: str,        # 로그용
    db,                     # DB 세션. ai_call_logs 저장용
    user_id: int,           # ai_call_logs 저장용
    game_id: int,           # ai_call_logs 저장용
) -> dict:
    # 성공 시
    return {
        "intent": "question",     # "question" | "guess"
        "reply": "YES",           # "YES" | "NO" | "UNANSWERABLE"
        "is_correct": False,      # intent가 guess이고 정답이면 True
        "confidence": 0.92,       # 의도 판단 확률 (0~1)
        "reason": "...",          # 판단 근거. 사용자에게 보내지 않고 로그에만 저장
        "model": "...",
        "latency_ms": 840,
    }
    # 실패 시 예외: AITimeoutError (10초), AIError (호출 실패, 또는 형식 오류 1회 재시도 후)
```

- `CORRECT`는 이 함수가 아니라 백엔드가 붙인다.
- AI 회사를 부를 때마다 `ai_call_logs`에 1줄을 저장하고 **바로 확정(commit)한다**. 성공, 시간 초과, 오류, 형식 오류 재시도를 모두 남긴다. 게임 저장(7단계)과 같은 트랜잭션으로 묶지 않는다. 묶으면 AI 오류로 게임 저장이 취소될 때 실패 기록도 사라진다.
- `ai_call_logs`와 `game_messages`는 다르다. `game_messages`는 차감된 입력만 1줄씩 남기고(사용자·관리자가 봄), `ai_call_logs`는 AI 호출 시도마다 남긴다(관리자만 봄, 실패·재시도 포함).
- `.env`의 `AI_PROVIDER=mock`이면 키 없이 가짜 결과를 돌려준다. 백엔드·프론트는 AI 파트가 끝나기 전에도 mock으로 전체 흐름을 테스트한다.

백엔드 처리 순서 (6번 API)

1. 입력 검증, 본인 게임인지 확인
2. `Idempotency-Key`가 있고 이미 저장된 키면 저장된 결과를 그대로 응답하고 끝 (차감 없음)
3. 게임이 진행 중인지 확인. 끝났으면 409 `GAME_ENDED`
4. `answer_turn` 호출 (이 안에서 `ai_call_logs` 저장). 예외면 게임 기록 저장·차감 없이 502/504. AI 호출 기록에는 실패가 남는다
5. `used_count + 1` (아래 "동시에 온 입력" 방식으로)
6. `is_correct`면 `reply = CORRECT`, 게임 `success`. 아니고 `used_count`가 20이면 게임 `failed`
   (판정 함수로 한 번 더 확인할지는 8장 확인 필요)
7. `game_messages`에 저장 (`idempotency_key`, `request_id` 포함)과 `games` 갱신을 한 번에 저장
8. 응답

## 7. 저장할 데이터

SQLite와 PostgreSQL 둘 다 돌아가도록 두 DB에 공통으로 있는 타입만 쓴다.

| 테이블 | 칸 | 담당 |
|---|---|---|
| `users` | id, email (unique), password_hash, nickname, role (`user`/`admin`), created_at | 김병현 |
| `categories` | id, code (unique), name, description | 김병현 |
| `words` | id, category_id, word, aliases (JSON 문자열), level (쉬움/보통/어려움), is_active. (`category_id`, `word`) unique | 김병현 |
| `games` | id, user_id, category_id, word_id, status, used_count, max_count (20), started_at, ended_at | 최정윤 |
| `game_messages` | id, game_id, seq, content, kind (`question`/`guess`), reply, idempotency_key (선택), request_id, created_at. (`game_id`, `idempotency_key`) unique, (`game_id`, `seq`) unique | 최정윤 |
| `ai_call_logs` | id, request_id, user_id, game_id, model, status (`success`/`timeout`/`error`), latency_ms, error_code, intent, confidence, reason, created_at | 이아인 |

- 정답 단어는 `games.word_id`로 연결한다.
- `game_messages` 한 줄은 입력과 AI 답을 같이 담는다 (사용자 줄, AI 줄을 따로 두지 않음). 답까지 나온 뒤 한 번만 저장하고 고치지 않으므로 메시지에는 상태가 없다. 게임 상태는 `games.status`에만 있다.
- `game_messages.request_id`로 그 입력의 `ai_call_logs`를 찾는다. 관리자 게임 대화 내용(13번)의 문답별 판단 근거(`reason`)를 여기서 가져온다.

### 동시에 온 입력

서로 다른 입력 두 개가 거의 동시에 오면 둘 다 "진행 중" 확인(3단계)을 통과해 20회를 넘길 수 있다 (예: 19회째에 두 입력이 함께 저장되어 21회). 같은 입력의 재시도는 `Idempotency-Key`로 막히지만, 다른 입력은 막히지 않는다 (탭 두 개 등).

- 차감은 조건을 건 UPDATE 한 문장으로 한다. 바뀐 줄이 0이면 다른 입력이 먼저 끝냈거나 횟수를 다 쓴 것이므로 409 `GAME_ENDED`로 응답하고 저장하지 않는다.

```sql
UPDATE games SET used_count = used_count + 1
WHERE id = :game_id AND status = 'in_progress' AND used_count < max_count
```

- `seq`는 차감 후의 `used_count`로 정한다. (`game_id`, `seq`) unique가 마지막 안전장치다.
- 이 UPDATE, `game_messages` 저장, `games.status` 변경은 한 트랜잭션이다. SQLite와 PostgreSQL 둘 다 같은 방식으로 동작한다 (`SELECT ... FOR UPDATE`는 SQLite에 없어서 쓰지 않는다).
- 이 경우 AI는 이미 불렸으므로 `ai_call_logs`에는 남는다.

### 초기 데이터 넣기 (seed)

- `python -m app.seed`로 실행한다. **서버 시작과 분리**해서, DB를 처음 준비할 때 한 번 돌린다.
- `app/data/words.json`을 읽어 `categories`, `words`에 넣는다. 이미 있는 카테고리(`code`)와 단어(`category_id`, `word`)는 건너뛴다. 여러 번 돌려도 중복되지 않는다.
- `.env`의 `ADMIN_EMAIL`, `ADMIN_PASSWORD`로 관리자 계정 1개를 만든다. 이미 있으면 건너뛴다.
- 단어를 고치거나 늘릴 때는 `words.json`을 수정해 PR로 올리고, merge 후 seed를 다시 돌린다. 관리자 화면에서 단어를 고치는 기능은 없다.
- 카테고리 `code`(영문)와 `description`은 seed 스크립트에 둔다 (`words.json`은 한글 카테고리 이름이 키라서).

### 서버 로그 이벤트 (REQ-08)

`request_received`, `game_started`, `ai_call_start`, `ai_call_success`, `ai_call_fail`, `db_save_success`, `db_save_fail`, `game_ended`

모든 줄에 `request_id`, `user_id`, `game_id`를 넣는다. 형식(key=value 또는 JSON)은 CM71-38에서 정한다.

## 8. 팀 확인 필요

- [ ] 진행 중인 게임이 있을 때 새 게임 시작: 그냥 허용(지금) vs 409로 막고 이어서 하기
- [ ] 판정 함수 보조 확인: LLM이 정답이라고 해도 입력에 정답·동의어가 없으면 오답 처리할지 ([game-rules 3.2](game-rules.md#32-판정-함수로-한-번-더-확인-제안-팀-결정-필요)). 제안: 채택
- [ ] 토큰 만료 24시간, 입력 제한 값(닉네임 2~12자, 입력 100자) 동의
- [ ] 관리자 사용자 상세 새로고침용 `GET /api/admin/users/{user_id}` 추가 여부
- [ ] 관리자 채팅 로그(13번) 화면: 회의 범위에는 있고 프로토타입에는 없음
- [ ] 각 담당자: 자기 API의 요청·응답 예시가 구현 계획과 맞는지
- [ ] DB 담당 재분배 (2장): `users`·`categories`·`words`·단어 목록·seed는 김병현, `ai_call_logs`는 이아인, `games`·`game_messages`는 최정윤
