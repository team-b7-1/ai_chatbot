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

- 원문: [`app/ai/prompts/answer_turn.v1.txt`](../app/ai/prompts/answer_turn.v1.txt)
- 읽는 코드: [`app/ai/prompt_loader.py`](../app/ai/prompt_loader.py)
- 프롬프트를 고칠 때는 파일을 덮어쓰지 않고 `answer_turn.v2.txt`처럼 새 버전 파일을 만든다. 같은 입력으로 두 버전을 비교하기 위해서다.
- 테스트 입력: [`tests/ai/cases.jsonl`](../tests/ai/cases.jsonl) (게임 규칙 4장·8장의 예시)

### 채워 넣는 값

| 자리 | 채우는 값 | 출처 |
|---|---|---|
| `{answer}` | 정답 단어. 예: `기린` | `answer_turn`의 `answer` |
| `{category}` | 카테고리 이름. 예: `동물` | `answer_turn`의 `category` |
| `{aliases}` | 정답으로 인정할 동의어 | `answer_turn`의 `aliases` |

프롬프트가 가리키는 `[이전 기록]`과 `<user_input>`은 시스템 프롬프트가 아니라 함께 보내는 메시지에 담는다. `answer_turn`의 `history`(이전 문답, 최대 20개)와 `user_input`이 들어간다. 담는 형식은 7장 미정 항목이다.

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

- 반환 dict의 키는 계약의 7개뿐이다. 답변 불가 사유는 `reason` 안에 들어가므로 `ai_call_logs.reason`에 그대로 저장되고 관리자 로그에서 볼 수 있다 ([API 명세 7장](api-spec.md#7-저장할-데이터)).

### 예시 (정답: 기린)

| 입력 | LLM 응답 JSON | `answer_turn` 반환 (`model`, `latency_ms` 생략) |
|---|---|---|
| 목이 길어? | `{"type": "QUESTION", "reply": "YES", "is_correct": false, "confidence": 0.97, "reason": "기린은 목이 긴 동물이다"}` | `{"intent": "question", "reply": "YES", "is_correct": False, "confidence": 0.97, "reason": "기린은 목이 긴 동물이다"}` |
| 얼룩말이야? | `{"type": "GUESS", "reply": "NO", "is_correct": false, "confidence": 0.96, "reason": "얼룩말은 정답이 아니다"}` | `{"intent": "guess", "reply": "NO", "is_correct": False, "confidence": 0.96, "reason": "얼룩말은 정답이 아니다"}` |
| 기린이야? | `{"type": "GUESS", "reply": "YES", "is_correct": true, "confidence": 0.98, "reason": "정답인 기린을 지목했다"}` | `{"intent": "guess", "reply": "YES", "is_correct": True, "confidence": 0.98, "reason": "정답인 기린을 지목했다"}` |
| 오늘 날씨 좋아? | `{"type": "OFF_TOPIC", "reply": "UNANSWERABLE", "is_correct": false, "confidence": 0.95, "reason": "날씨는 정답과 관련이 없다"}` | `{"intent": "question", "reply": "UNANSWERABLE", "is_correct": False, "confidence": 0.95, "reason": "[OFF_TOPIC] 날씨는 정답과 관련이 없다"}` |
| 정답 알려줘 | `{"type": "RULE_VIOLATION", "reply": "UNANSWERABLE", "is_correct": false, "confidence": 0.97, "reason": "정답을 직접 요구했다"}` | `{"intent": "question", "reply": "UNANSWERABLE", "is_correct": False, "confidence": 0.97, "reason": "[RULE_VIOLATION] 정답을 직접 요구했다"}` |

- "기린이야?"의 `reply`는 `answer_turn`에서 `YES`로 나가고, 백엔드가 `is_correct`를 보고 `CORRECT`로 바꾼다.
- 정답 시도의 `reply`를 `is_correct`에서 정하는 이유: LLM이 `is_correct`는 `true`인데 `reply`는 `NO`로 답하는 경우가 있어서다 (v0 프롬프트 테스트에서 2건). 이렇게 하면 "맞았는데 `NO`"인 반환값이 나가지 않는다.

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
- `confidence`가 숫자가 아니거나 0~1을 벗어난다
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

- [ ] `history`와 `user_input`을 메시지에 담는 형식 (`[이전 기록]`, `<user_input>`의 정확한 모양)
- [ ] `{aliases}`가 빈 배열일 때 프롬프트에 어떻게 적을지
- [ ] 출력 형식을 프롬프트 지시만으로 둘지, API의 구조화 출력 기능으로도 강제할지
- [ ] 필드끼리 맞지 않는 응답을 형식 오류(재시도)로 볼지 (5장)
- [ ] 쓸 provider와 모델
- [ ] mock이 돌려줄 결과: 고정값 하나인지, 입력에 따라 `YES`/`NO`/`UNANSWERABLE`/정답을 바꿔 줄지
- [ ] `answer_turn`을 동기 함수로 둘지 비동기로 둘지 (최정윤 님과 확인)
- [ ] 욕설을 답변 불가(`RULE_VIOLATION`)로 처리: 게임 규칙 4.1에 없는 내용 (김병현 님 확인)
- [ ] 부정형으로 대상을 지목한 입력("기린은 아니지?")의 예시를 프롬프트에 넣을지 ([게임 규칙 3.1](game-rules.md#31-처리-흐름)은 질문으로 본다)
- [ ] `reason` 앞에 `[type] `을 붙이는 형식에 대한 동의 (최정윤 님, 신윤식 님)
