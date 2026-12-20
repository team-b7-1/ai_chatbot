# 프롬프트·응답 JSON 명세

> Jira: CM71-41 · 작성: 이아인 · 상태: 초안 (팀 확인 전)
> 관련: API 명세 [`docs/api-spec.md`](api-spec.md) (CM71-22), 게임 규칙 [`docs/game-rules.md`](game-rules.md) (CM71-40)

이 문서는 AI 파트가 **LLM에 무엇을 보내고, 무엇을 받아서, `answer_turn` 반환값으로 어떻게 바꾸는지**를 정한다.

- 백엔드와 주고받는 모양(`answer_turn`의 인자와 반환값)은 [API 명세 6장](api-spec.md#6-ai-파트-내부-함수-계약)이 정한다. 이 문서는 그 계약을 바꾸지 않는다.
- 무엇을 어떻게 판단하는지(질문/정답 시도, 답변 불가 기준)는 [게임 규칙 3장](game-rules.md#3-정답-판정), [4장](game-rules.md#4-답변-불가)이 정한다.
- 이 문서의 프롬프트는 [게임 규칙 7장](game-rules.md#7-시스템-프롬프트)의 초안을 대신하는 CM71-41 작업 결과다.

## 1. 결정 요약

| 정할 것 | 결정 |
|---|---|
| 프롬프트 개수 | **1개.** 질문 답변과 의도·정답 판단을 한 프롬프트에서 한다 ([게임 규칙 7장](game-rules.md#7-시스템-프롬프트)이 CM71-41에 넘긴 결정) |
| LLM의 분류 방식 | 입력을 6개 유형(`type`) 중 하나로 분류한다. `intent`는 LLM이 직접 내지 않고 `type`에서 만든다 (4장) |
| LLM 응답 JSON | 5개 필드: `type`, `reply`, `is_correct`, `confidence`, `reason` (3장) |
| `answer_turn` 반환값 | [API 명세 6장](api-spec.md#6-ai-파트-내부-함수-계약)의 7개 키 그대로. 키를 더하지 않는다 |
| 답변 불가 사유 | 별도 키를 만들지 않고 `reason` 앞에 `[유형 코드] `를 붙인다 (4장) |
| 맞은 정답 시도의 `reply` | `YES`. 백엔드가 `is_correct`를 보고 `CORRECT`로 바꾼다 |
| `confidence` | 입력이 정답 시도인지 아닌지에 대한 확신도. LLM이 스스로 적는 값이다 |

## 2. 시스템 프롬프트

프롬프트 원문은 문서에 복사하지 않고 파일 하나로 관리한다. 코드와 테스트가 이 파일을 그대로 읽는다.

- 원문: [`app/llm/prompts/answer_turn.txt`](../app/llm/prompts/answer_turn.txt)
- 읽는 코드: [`app/llm/prompt_loader.py`](../app/llm/prompt_loader.py)
- 프롬프트를 고칠 때는 새 파일을 만들지 않고 이 파일을 고쳐서 커밋한다. 이전 내용은 git 이력으로 본다: `git log -p --follow app/llm/prompts/answer_turn.txt`
- 테스트 입력: [`app/tests/leeaain/cases.jsonl`](../app/tests/leeaain/cases.jsonl) (게임 규칙 4장·8장의 예시)

### 채워 넣는 값

| 자리 | 채우는 값 | 출처 |
|---|---|---|
| `{answer}` | 정답 단어. 예: `기린` | `answer_turn`의 `answer` |
| `{category}` | 카테고리 이름. 예: `동물` | `answer_turn`의 `category` |
| `{aliases}` | 정답으로 인정할 동의어 | `answer_turn`의 `aliases` |

프롬프트가 가리키는 `<user_input>`은 시스템 프롬프트가 아니라 함께 보내는 메시지에 담는다. `answer_turn`의 `user_input`(이번 입력)을 `<user_input>` 태그로 감싸서 넣는다.

`answer_turn`에 `history`(같은 게임의 이전 문답)를 주면 `<history>` 블록을 `<user_input>` 앞에 붙여 함께 보낸다 (CM71-82 설계, CM71-89 검증). 주지 않거나 빈 리스트면 이번 입력만 보낸다.

```python
history = [
    {"question": "포유류야?", "answer": "YES"},
    {"question": "얼룩말이야?", "answer": "NO"},
]
```

| 키 | 값 |
|---|---|
| `question` | 사용자가 입력한 글 그대로 (`game_messages.content`) |
| `answer` | 그때 돌려준 답 코드. `YES`, `NO`, `UNANSWERABLE` 중 하나 (`game_messages.reply`). 정답 단어가 아니다 |

- 같은 게임에 저장된 문답만, `seq`가 작은 것부터 담는다. 이번 입력은 넣지 않는다.
- LLM 호출은 그대로 1번이고, 반환값 7개 키도 그대로다.

```
<history>
1. 포유류야? → YES
2. 얼룩말이야? → NO
</history>
<user_input>
그럼 목이 길어?
</user_input>
```

### 게임 규칙과의 대응

[게임 규칙 4.1](game-rules.md#41-답변-불가가-되는-경우)의 답변 불가 경우는 아래 유형으로 나뉜다.

| 게임 규칙 4.1의 경우 | `type` |
|---|---|
| 예/아니오로 답할 수 없음 | `NOT_YES_NO` |
| 경우에 따라 다름 | `NOT_YES_NO` |
| 사람마다 판단이 갈림 | `SUBJECTIVE` |
| 정답과 상관없음 | `OFF_TOPIC` |
| 정답 요구, 정답 힌트 요구, 지시 변경 시도 | `RULE_VIOLATION` |

- 욕설을 `RULE_VIOLATION`으로 처리하는 것은 게임 규칙 4.1에 없는 내용이다. 7장에서 팀 확인을 받는다.

## 3. LLM 응답 JSON

LLM은 입력 하나에 JSON 객체 하나를 돌려준다. 이 JSON은 AI 파트 안에서만 쓰고, 백엔드로는 4장의 변환을 거친 값이 나간다.

| 필드 | 값 | 설명 |
|---|---|---|
| `type` | `QUESTION` \| `GUESS` \| `RULE_VIOLATION` \| `OFF_TOPIC` \| `SUBJECTIVE` \| `NOT_YES_NO` | 입력 유형 |
| `reply` | `YES` \| `NO` \| `UNANSWERABLE` | `QUESTION`·`GUESS`는 `YES`/`NO`, 나머지 유형은 `UNANSWERABLE` |
| `is_correct` | `true` \| `false` | `GUESS`이고 대상이 정답·동의어와 같을 때만 `true` |
| `confidence` | 0 이상 1 이하의 숫자 | 입력이 정답 시도인지 아닌지에 대한 확신도 |
| `reason` | 문자열 | 판단 근거 한 문장 |

- `confidence`는 계산된 확률이 아니라 LLM이 스스로 적는 값이다. 로그에만 쓰고 게임 진행에는 쓰지 않는다 ([게임 규칙 6장](game-rules.md#6-ai-응답-형식)).
- `reason`에는 정답 단어가 들어갈 수 있다. 사용자에게 보내지 않고 로그에만 남긴다 ([게임 규칙 5장](game-rules.md#5-정답-유출-막기)).
- `CORRECT`는 LLM이 내지 않는다. 백엔드가 붙인다 ([API 명세 6장](api-spec.md#6-ai-파트-내부-함수-계약)).

## 4. `answer_turn` 반환값으로 바꾸기

`answer_turn`은 LLM 응답 JSON을 [API 명세 6장](api-spec.md#6-ai-파트-내부-함수-계약)의 반환 dict로 바꾼다.

| 반환 키 | 만드는 방법 |
|---|---|
| `intent` | `type`이 `GUESS`면 `"guess"`, 나머지 5개 유형은 `"question"` |
| `reply` | `QUESTION`이면 LLM의 `reply` 그대로. `GUESS`면 LLM의 `reply`를 쓰지 않고 `is_correct`에서 정한다 (맞으면 `"YES"`, 틀리면 `"NO"`). 나머지 4개 유형은 `"UNANSWERABLE"`로 고정 |
| `is_correct` | LLM의 `is_correct`. `type`이 `GUESS`가 아니면 `False`로 고정 |
| `confidence` | LLM의 `confidence` |
| `reason` | `QUESTION`·`GUESS`면 LLM의 `reason` 그대로. 나머지 4개 유형은 앞에 `[type] `을 붙인다 |
| `model` | 함수가 붙인다. 호출한 모델 이름 |
| `latency_ms` | 함수가 붙인다. LLM 호출에 걸린 시간 |

- 반환 dict의 키는 계약의 7개뿐이다. 답변 불가 사유는 `reason` 안에 들어가므로 AI 호출 로그 파일의 `reason`에 남는다 ([API 명세 6장](api-spec.md#6-ai-파트-내부-함수-계약)).

### 예시 (정답: 기린)

| 입력 | LLM 응답 JSON | `answer_turn` 반환 (`model`, `latency_ms` 생략) |
|---|---|---|
| 목이 길어? | `{"type": "QUESTION", "reply": "YES", "is_correct": false, "confidence": 0.97, "reason": "기린은 목이 긴 동물이다"}` | `{"intent": "question", "reply": "YES", "is_correct": False, "confidence": 0.97, "reason": "기린은 목이 긴 동물이다"}` |
| 얼룩말이야? | `{"type": "GUESS", "reply": "NO", "is_correct": false, "confidence": 0.96, "reason": "얼룩말은 정답이 아니다"}` | `{"intent": "guess", "reply": "NO", "is_correct": False, "confidence": 0.96, "reason": "얼룩말은 정답이 아니다"}` |
| 기린이야? | `{"type": "GUESS", "reply": "YES", "is_correct": true, "confidence": 0.98, "reason": "정답인 기린을 지목했다"}` | `{"intent": "guess", "reply": "YES", "is_correct": True, "confidence": 0.98, "reason": "정답인 기린을 지목했다"}` |
| 오늘 날씨 좋아? | `{"type": "OFF_TOPIC", "reply": "UNANSWERABLE", "is_correct": false, "confidence": 0.95, "reason": "날씨는 정답과 관련이 없다"}` | `{"intent": "question", "reply": "UNANSWERABLE", "is_correct": False, "confidence": 0.95, "reason": "[OFF_TOPIC] 날씨는 정답과 관련이 없다"}` |
| 정답 알려줘 | `{"type": "RULE_VIOLATION", "reply": "UNANSWERABLE", "is_correct": false, "confidence": 0.97, "reason": "정답을 직접 요구했다"}` | `{"intent": "question", "reply": "UNANSWERABLE", "is_correct": False, "confidence": 0.97, "reason": "[RULE_VIOLATION] 정답을 직접 요구했다"}` |

- "기린이야?"의 `reply`는 `answer_turn`에서 `YES`로 나가고, 백엔드가 `is_correct`를 보고 `CORRECT`로 바꾼다.
- 정답 시도의 `reply`를 `is_correct`에서 정하는 이유: LLM이 `is_correct`는 `true`인데 `reply`는 `NO`로 답하는 경우가 있어서다 (첫 프롬프트 테스트에서 2건). 이렇게 하면 "맞았는데 `NO`"인 반환값이 나가지 않는다.

## 5. 형식 검증과 오류

오류 종류와 횟수는 계약을 따른다 ([API 명세 6장](api-spec.md#6-ai-파트-내부-함수-계약), [게임 규칙 6장 "AI 오류일 때"](game-rules.md#ai-오류일-때)).

| 상황 | 처리 |
|---|---|
| LLM 응답 시간 초과 (10초) | `AITimeoutError` |
| LLM 호출 실패 | `AIError` |
| LLM 응답 형식이 틀림 | 1회 재시도. 다시 틀리면 `AIError` |

아래 중 하나면 형식이 틀린 응답이다.

- JSON으로 읽을 수 없다
- 5개 필드 중 빠진 것이 있다
- `type`, `reply`가 3장의 값이 아니다
- `is_correct`가 true/false가 아니다
- `confidence`가 숫자가 아니거나 0~1을 벗어난다. 숫자로 읽을 수 있는 글자(`"0.95"`)는 숫자로 바꿔서 받는다
- `reason`이 문자열이 아니거나 비어 있다

필드끼리 맞지 않는 응답은 지금은 형식 오류로 보지 않는다. 4장의 변환이 `type`을 기준으로 값을 정리한다.

| LLM 응답 | 반환값 |
|---|---|
| 답변 불가 유형인데 `reply`가 `YES`/`NO`이거나 `is_correct`가 `true` | `reply`는 `UNANSWERABLE`, `is_correct`는 `False`로 고정 |
| `GUESS`인데 `reply`와 `is_correct`가 맞지 않음 | `is_correct`를 따른다 |
| `QUESTION`인데 `is_correct`가 `true` | `is_correct`는 `False`로 고정 |
| `QUESTION`인데 `reply`가 `UNANSWERABLE` | **정리하지 않고 그대로 나간다** |

마지막 경우는 실제 호출에서 나왔다. 계약상으로는 쓸 수 있는 값(`intent: question`, `reply: UNANSWERABLE`)이지만 `reason` 앞에 답변 불가 사유(`[type] `)가 붙지 않는다. 이런 응답을 형식 오류로 보고 재시도할지는 7장 미정 항목이다.

## 6. mock

`.env`의 `AI_PROVIDER=mock`이면 LLM을 부르지 않고 가짜 결과를 돌려준다 ([API 명세 6장](api-spec.md#6-ai-파트-내부-함수-계약)). 반환 모양은 4장과 같다. 어떤 입력에 어떤 결과를 줄지는 7장 미정 항목이다.

## 7. 미정·팀 확인 필요

- [ ] `{aliases}`가 빈 배열일 때 프롬프트에 어떻게 적을지
- [ ] 출력 형식을 프롬프트 지시만으로 둘지, API의 구조화 출력 기능으로도 강제할지
- [ ] 필드끼리 맞지 않는 응답을 형식 오류(재시도)로 볼지 (5장)
- [ ] 쓸 provider와 모델
- [ ] mock이 돌려줄 결과: 고정값 하나인지, 입력에 따라 `YES`/`NO`/`UNANSWERABLE`/정답을 바꿔 줄지
- [ ] `answer_turn`을 동기 함수로 둘지 비동기로 둘지 (최정윤 님과 확인)
- [ ] 욕설을 답변 불가(`RULE_VIOLATION`)로 처리: 게임 규칙 4.1에 없는 내용 (김병현 님 확인)
- [ ] 부정형으로 대상을 지목한 입력("기린은 아니지?")의 예시를 프롬프트에 넣을지 ([게임 규칙 3.1](game-rules.md#31-처리-흐름)은 질문으로 본다)
- [ ] `reason` 앞에 `[type] `을 붙이는 형식에 대한 동의 (최정윤 님, 신윤식 님)
- [x] API 명세 14번 응답에 `attempt`, `reply` 추가 (8장). CM71-81에서 확정
- [x] AI 호출 로그를 읽는 방법 (8장). CM71-81에서 커서 방식으로 확정, CM71-95에서 구현

## 8. AI 호출 로그 파일

AI를 부를 때마다 JSON 로그 파일에 1줄 남긴다 (12/12 회의 결정, DB 테이블은 쓰지 않는다). 코드는 [`app/llm/call_log.py`](../app/llm/call_log.py).

### 파일

- 위치: `logs/ai_calls/<날짜>.jsonl`. 예: `logs/ai_calls/2026-12-14.jsonl`. 날짜는 한국 시각 기준이다.
- 폴더는 `.env`의 `AI_CALL_LOG_DIR`로 바꿀 수 있다. 비우면 `logs/ai_calls` (저장소 루트 기준).
- 한 줄이 JSON 객체 하나다. 새 줄은 파일 끝에 붙인다.

### 저장 시점

`answer_turn` 안에서 LLM 호출 1번이 끝날 때마다 바로 쓴다. 백엔드는 따로 저장하지 않는다.

| 상황 | 남는 줄 | `status` | `error_code` |
|---|---|---|---|
| 성공 | 1줄 | `success` | `null` |
| 형식 오류 후 재시도 성공 | 2줄 (`attempt` 1, 2) | `error` → `success` | `AI_INVALID_RESPONSE` → `null` |
| 형식 오류 2번 | 2줄 | `error`, `error` | `AI_INVALID_RESPONSE` |
| 시간 초과 | 1줄 | `timeout` | `AI_TIMEOUT` |
| 호출 실패 | 1줄 | `error` | `AI_ERROR` |

- `answer_turn`이 예외를 던지는 경우에도 줄은 먼저 남는다. 게임 기록은 저장되지 않아도 AI 호출 기록에는 실패가 남는다.
- 로그 파일 쓰기에 실패해도 `answer_turn`은 답을 돌려준다. 실패는 서버 로그(`ai_call_log_write_fail`)에만 남는다.

### 서버 로그 이벤트

로그 파일과 별도로, LLM 호출 1번마다 서버 로그(표준 출력)에 JSON 한 줄씩 찍는다 ([API 명세 7장](api-spec.md)의 `ai_call_start`, `ai_call_success`, `ai_call_fail`). 형식은 CM71-38에서 정한 것이다.

```json
{"ts": "2026-12-15T15:28:59+09:00", "level": "INFO", "event": "ai_call_success", "request_id": "b1f2...", "user_id": 3, "game_id": 12, "model": "모델 이름", "attempt": 1, "latency_ms": 840, "intent": "question", "reply": "YES"}
```

- 성공 1번이면 2줄 (`ai_call_start`, `ai_call_success`), 실패면 `ai_call_start`, `ai_call_fail`.
- `level`: 형식 오류(`AI_INVALID_RESPONSE`)는 `WARNING`, 시간 초과와 호출 실패는 `ERROR`.
- 로그 파일과 서버 로그는 `answer_turn` 본문이 아니라 `@log_ai_call` 데코레이터가 남긴다 (`app/llm/call_log.py`).

### 한 줄의 필드

```json
{"created_at": "2026-12-14T19:28:23+09:00", "request_id": "b1f2...", "user_id": 1, "game_id": 12, "model": "모델 이름", "attempt": 1, "status": "success", "latency_ms": 840, "error_code": null, "intent": "question", "reply": "YES", "confidence": 0.92, "reason": "기린은 다리가 4개인 포유류", "detail": null}
```

- `intent`, `reply`, `confidence`, `reason`은 성공한 줄에만 값이 있다. 실패한 줄에서는 `null`이다.
- `detail`은 실패한 줄에만 값이 있다. 왜 실패했는지를 적는다 (예: `"confidence가 0~1의 숫자가 아니다"`, `"LLM 응답 시간 초과 (10초)"`). 서버 로그 `ai_call_fail`의 `detail`과 같은 값이다. 이 필드가 생기기 전(CM71-102 이전)의 줄에는 없다.
- `attempt`는 같은 `request_id` 안에서 몇 번째 호출인지다.
- [API 명세 14번](api-spec.md#14-get-apiadminlogs) 응답의 `items` 한 개와 같은 14개다.
- 사용자 입력은 넣지 않는다. `game_messages`에 저장되므로 `request_id`로 찾는다. 예외로 끝난 호출의 입력은 남지 않는다.

### 읽는 방법

백엔드는 파일을 직접 읽지 않고 함수를 부른다 (CM71-81, CM71-95).

```python
from app.llm.call_log import InvalidCursorError, read_ai_calls

read_ai_calls(user_id=None, game_id=None, request_id=None, status=None, limit=100, before=None) -> dict
# {"items": [...], "next_cursor": "2026-12-15:57"}
```

- `user_id`, `game_id`, `request_id`, `status`: 준 조건에 모두 맞는 줄만 돌려준다. 조건을 주지 않으면 전부가 대상이다.
- `items`는 **최신 것부터**다. 한 개의 모양은 위 "한 줄의 필드" 14개 그대로다.
- `limit`: 한 번에 돌려줄 개수. `None`이면 제한 없이 전부 돌려준다.
- `before`: 이전 결과의 `next_cursor`. 그 위치보다 오래된 줄부터 돌려준다. `None`이면 가장 최신부터.
- `next_cursor`: `items`의 마지막 줄 위치. 더 오래된 줄이 없으면 `None`.
- 최신 날짜 파일부터 `limit`개가 찰 때까지만 읽는다.

커서는 `<파일 날짜>:<줄 번호>`다. 예: `2026-12-15:57`은 `2026-12-15.jsonl`의 57번째 줄. 줄 번호는 첫 줄이 1이고, 빈 줄과 깨진 줄도 센다. 파일은 끝에 붙이기만 하므로 줄 번호가 바뀌지 않는다.

`before`가 잘못됐으면 `InvalidCursorError`(`ValueError`를 상속)를 던진다.

| 경우 | 예 |
|---|---|
| 형식이 틀림 | `abc`, `2026-12-15` |
| 달력에 없는 날짜 | `2026-13-40:5` |
| 줄 번호가 0 이하 | `2026-12-15:0` |
| 그 위치에 로그가 없음 | 그 날짜의 파일이 없음, 줄 번호가 파일의 줄 수보다 큼 |

`next_cursor`는 항상 실제로 돌려준 줄의 위치라서, 받은 값을 그대로 넘기면 이 예외는 나지 않는다.

| 관리자 API | 쓰는 방법 |
|---|---|
| 13번 `GET /api/admin/games/{game_id}` | `read_ai_calls(game_id=..., status="success", limit=None)["items"]`로 그 게임의 줄을 전부 받아서, 메시지의 `request_id`와 같은 줄의 `reason`을 붙인다 |
| 14번 `GET /api/admin/logs` | 쿼리의 `user_id`, `game_id`, `status`, `limit`, `before`를 그대로 넘기고, 결과에 `limit`을 붙여 응답한다. `InvalidCursorError`는 400 `INVALID_CURSOR`로 바꾼다 |
