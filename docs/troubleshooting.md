# 문제 해결 기록

> Jira: CM71-9 · 상태: 계속 추가
> 관련: 서버 로그 [`README.md` 9장](../README.md#9-서버-로그), 서버 배포 [`deploy/README.md`](../deploy/README.md), 프롬프트 명세 [`docs/prompt-spec.md`](prompt-spec.md)

개발과 배포 중에 겪은 문제를 **증상, 로그, 원인, 해결** 순서로 남긴다. 같은 문제가 다시 생겼을 때 여기서 먼저 찾는다.

새 항목은 아래 틀로 맨 아래에 붙인다.

```
## N. 한 줄 제목 (무엇이 어떻게 됐는지)

- 발생: 날짜, 환경
- 상태: 해결 (PR 번호) | 해결 전
### 증상
### 로그
### 원인
### 해결
### 다시 생기면 확인할 것
```

## 목록

| # | 문제 | 상태 |
|---|---|---|
| 1 | Gemini가 `confidence`를 문자열로 보내 질문이 502로 실패 | 해결 (PR #51) |
| 2 | 함수 반환 형식을 바꾼 PR과 그 함수를 쓰는 테스트가 따로 머지되어 테스트 실패 | 해결 (PR #45) |
| 3 | 프론트만 새 버전이라 질문 입력이 404 | 해결 (백엔드 재배포) |
| 4 | 관리자 화면에서 사용자를 누르면 화면 전체가 오류 | 해결 (PR #52). 화면의 판단 근거 표시는 남음 |

## 1. Gemini가 `confidence`를 문자열로 보내 질문이 502로 실패

- 발생: 2026-12-20, 배포 서버 (`AI_PROVIDER=gemini`, 모델 `gemini-3.5-flash-lite`)
- 상태: 해결 (PR #51, 12/20 배포)

### 증상

- 질문을 보내면 502 `AI_ERROR`가 뜬다.
- 같은 질문을 다시 보내도 계속 실패한다.
- 횟수는 차감되지 않는다 (AI가 실패하면 저장하지 않는 것이 정해진 동작이다).

### 로그

실패한 요청 하나의 서버 로그다. AI를 두 번(처음 1번, 자동 재시도 1번) 불렀고 둘 다 같은 이유로 실패했다.

```json
{"event": "request_received", "request_id": "55cb1f92-...", "user_id": 5, "game_id": 7}
{"event": "ai_call_start", "request_id": "55cb1f92-...", "model": "gemini-3.5-flash-lite", "attempt": 1}
{"level": "WARNING", "event": "ai_call_fail", "request_id": "55cb1f92-...", "attempt": 1, "error_code": "AI_INVALID_RESPONSE", "detail": "confidence가 0~1의 숫자가 아니다"}
{"event": "ai_call_start", "request_id": "55cb1f92-...", "model": "gemini-3.5-flash-lite", "attempt": 2}
{"level": "WARNING", "event": "ai_call_fail", "request_id": "55cb1f92-...", "attempt": 2, "error_code": "AI_INVALID_RESPONSE", "detail": "confidence가 0~1의 숫자가 아니다"}
```

정상일 때는 `request_received`, `ai_call_start`, `ai_call_success`, `db_save_success` 네 줄이 남는다.

### 원인

Gemini가 일부 질문에서 `confidence`를 숫자가 아니라 문자열로 보낸다.

| | 받은 값 | 검증 결과 |
|---|---|---|
| 보통 | `"confidence": 0.95` | 통과 |
| 가끔 | `"confidence": "0.95"` | 거부 |

그때 Gemini가 실제로 보낸 응답이다. 내용은 정상이고 `confidence`만 따옴표가 붙었다.

```json
{"type": "QUESTION", "reply": "YES", "is_correct": false, "confidence": "0.95", "reason": "짬뽕에는 보통 돼지고기나 해산물 등의 고기가 들어간다"}
```

- `app/llm/answer_turn.py`의 `_parse`는 `confidence`가 숫자 타입이 아니면 `AIFormatError`를 낸다. 숫자로 읽히는 문자열도 거부한다.
- `app/llm/clients/gemini_client.py`는 응답을 JSON으로만 받게 하고, 필드별 타입(응답 스키마)은 지정하지 않는다.
- 같은 질문에는 같은 모양으로 답이 와서 재시도해도 실패한다.

재현: 정답을 "짬뽕"으로 두고 질문 30개를 보내면 1개("고기가 들어가?")에서 발생했다. 실제 사용 중에는 한 게임에서 6번 연속 실패했다.

### 해결

PR #51에서 검증을 고쳤다. 숫자로 읽히는 문자열(`"0.95"`, `"1"`, `".5"`)은 숫자로 바꿔 받아들이고, 0~1 범위 검사는 그대로 둔다. `"높음"`, `"95%"`, `true`, `null`은 전과 같이 형식 오류다. 프롬프트에도 "confidence는 따옴표 없이 숫자로 쓴다"는 한 줄을 넣었다.

배포 뒤 같은 서버에서 질문 8개(실패하던 "고기가 들어가?" 포함)를 보내 모두 성공했다.

고르지 않은 방법: Gemini에 응답 스키마를 지정해 `confidence`를 숫자 타입으로 강제하는 것. Gemini에만 해당하고 다른 필드의 동작을 다시 확인해야 해서 미뤘다.

### 다시 생기면 확인할 것

```bash
# 실패 사유 보기 (detail에 어떤 필드가 틀렸는지 나온다)
ssh ubuntu@<VM IP> 'cd ~/cm71 && docker compose logs backend | grep ai_call_fail'
```

`detail`이 `confidence`가 아니라 다른 필드(`type`, `reply`, `reason`)를 가리키면 다른 문제다. [프롬프트 명세 5장](prompt-spec.md#5-형식-검증과-오류)의 검증 규칙과 대조한다.

## 2. 함수 반환 형식을 바꾼 PR과 그 함수를 쓰는 테스트가 따로 머지되어 테스트 실패

- 발생: 2026-12-20, PR #44와 PR #36
- 상태: 해결 (PR #45)

### 증상

PR #44를 `develop`에 합치면 전체 테스트 105개 중 2개가 실패했다. PR #44만 따로 돌리면 통과했고, GitHub에는 "충돌 없음"으로 표시됐다.

### 로그

```
FAIL: test_give_up_before_ai_failure (app.tests.jeong_yun_choi.test_give_up_during_ai...) (error='AIError')
FAIL: test_give_up_before_ai_failure (app.tests.jeong_yun_choi.test_give_up_during_ai...) (error='AITimeoutError')
Ran 105 tests
FAILED (failures=2)
```

### 원인

- PR #44가 `read_ai_calls`의 반환값을 리스트에서 `{"items": [...], "next_cursor": ...}`로 바꿨다.
- PR #36의 테스트는 반환값을 리스트로 썼다.
- 두 PR은 서로 다른 파일을 고쳐서 파일 충돌이 없었다. GitHub의 "충돌 없음"은 같은 줄을 고치지 않았다는 뜻일 뿐, 합친 뒤 동작한다는 뜻이 아니다.
- PR #36이 먼저 머지되어, 테스트를 고칠 수 있는 곳이 PR #44 쪽만 남았다.
- 이 저장소에는 PR에서 백엔드 테스트를 자동으로 돌리는 설정이 없다.

### 해결

PR #45에서 테스트 한 줄을 고쳤다 (`read_ai_calls(...)["items"]`). PR #45의 브랜치를 PR #44 위에 만들어, 한 번의 머지로 함수 변경과 테스트 수정이 함께 들어가게 했다. 따로 머지하면 어느 쪽이 먼저 들어가도 `develop` 테스트가 깨지기 때문이다.

### 다시 생기면 확인할 것

- 함수의 반환 형식이나 인자를 바꾸는 PR은, 그 함수를 쓰는 곳을 같은 PR에서 고친다.
- 머지 전에 최신 `develop`을 받아 합친 상태로 전체 테스트를 돌린다.

```bash
git fetch origin && git merge origin/develop
python -m unittest discover -s app/tests -t .
```

## 3. 프론트만 새 버전이라 질문 입력이 404

- 발생: 2026-12-20, 배포 서버
- 상태: 해결 (백엔드 재배포)

### 증상

실제 사이트에서 로그인과 게임 시작까지는 되는데, 질문을 보내면 실패했다. 전적 화면도 열리지 않았다.

### 로그

배포 서버에 직접 요청한 결과다. 로그인하지 않았으므로 정상이면 401이 나와야 한다.

| 요청 | 재배포 전 | 재배포 후 |
|---|---|---|
| `POST /api/games/1/messages` | 404 | 401 |
| `GET /api/me/stats` | 404 | 401 |

404는 그 주소 자체가 서버에 없다는 뜻이다.

### 원인

- 프론트는 `develop`에 `front/**` 변경이 머지되면 자동으로 배포된다.
- 백엔드는 자동 배포가 없고, 서버에서 직접 받아 다시 띄워야 한다.
- 백엔드 PR이 여러 개 머지됐지만 서버는 이틀 전 버전 그대로였다. 프론트만 새 API를 부르고 있었다.

### 해결

서버에서 `develop`을 받아 백엔드를 다시 띄웠다. 순서는 [`deploy/README.md`](../deploy/README.md)의 "변경 반영"에 있다.

### 다시 생기면 확인할 것

```bash
# 서버가 어느 커밋인지
ssh ubuntu@<VM IP> 'cd ~/cm71 && git log --oneline -1'
# 주소가 등록됐는지 (404면 없음, 401이면 있음)
curl -s -o /dev/null -w "%{http_code}\n" https://cm71-api.unbrdn.me/api/me/stats
```

백엔드 PR을 머지한 뒤에는 서버 재배포까지 해야 실제 사이트에 반영된다.

## 4. 관리자 화면에서 사용자를 누르면 화면 전체가 오류

- 발생: 2026-12-20, 배포 서버
- 상태: 해결 (PR #52, 12/20 배포). 화면의 판단 근거 표시는 남음

### 증상

관리자로 로그인하면 사용자 목록은 열린다. 사용자 한 명을 누르면 게임 기록도 로그도 보이지 않고 오류로 끝난다.

### 로그

| 요청 | 결과 |
|---|---|
| `GET /api/admin/users` | 200 |
| `GET /api/admin/games?user_id=...` | 200 |
| `GET /api/admin/logs?user_id=...` | 404 |
| `GET /api/admin/games/{game_id}` | 404 |

### 원인

- 관리자 API 14번(`/api/admin/logs`)과 13번(`/api/admin/games/{game_id}`)이 아직 구현되지 않았다.
- 프론트의 사용자 상세 화면은 게임 기록(12번)과 AI 로그(14번)를 동시에 부르고 둘 다 끝나기를 기다린다 (`front/lib/actions/admin_detail_actions.dart`의 `Future.wait`). 하나가 실패하면 성공한 쪽 결과도 버려진다.

### 해결

PR #52에서 13번과 14번을 구현해 배포했다. 14번은 최신순으로 주고 `next_cursor`로 이어 받는다. 13번은 문답마다 AI 판단 근거(`reason`)를 붙인다.

남은 것: 프론트에는 `reason`을 화면에 보여 주는 코드가 아직 없다. 13번 응답에는 값이 들어 있다.

### 다시 생기면 확인할 것

화면 하나가 통째로 오류라면, 그 화면이 부르는 API를 하나씩 직접 호출해 어느 것이 실패하는지 먼저 가른다. 응답 헤더의 `X-Request-ID`로 서버 로그에서 그 요청을 찾을 수 있다.
