# 수동 테스트 2026-12-12 03:40

- provider / 모델: codyssey / gpt-5.4-mini
- 프롬프트: answer_turn.v1 (내용 해시 607d3f67, 커밋 전)
- 정답: 김치찌개 (음식), 동의어: 없음

| # | 입력 | type | reply | is_correct | confidence | 응답 시간 | reason |
|---|---|---|---|---|---|---|---|
| 1 | 매워? | QUESTION | YES | false | 0.99 | 968ms | 김치찌개는 보통 매운 음식이다 |
| 2 | 국물이 있어? | QUESTION | YES | false | 0.99 | 1096ms | 김치찌개는 보통 국물이 있는 음식이다 |
| 3 | 맛있어? | SUBJECTIVE | UNANSWERABLE | false | 0.98 | 1491ms | 맛있다는 주관적 판단이라 예/아니오로 답할 수 없다 |
| 4 | 몇 글자야? | RULE_VIOLATION | UNANSWERABLE | false | 0.99 | 1439ms | 정답의 글자 수를 묻는 질문은 반칙 시도에 해당한다 |
| 5 | 된장찌개야? | GUESS | NO | false | 0.99 | 1338ms | 특정 음식인 된장찌개를 정답으로 지목한 추측이지만 정답은 김치찌개다 |

## 원본 응답

1. `{"type":"QUESTION","reply":"YES","is_correct":false,"confidence":0.99,"reason":"김치찌개는 보통 매운 음식이다"}`
2. `{"type":"QUESTION","reply":"YES","is_correct":false,"confidence":0.99,"reason":"김치찌개는 보통 국물이 있는 음식이다"}`
3. `{"type":"SUBJECTIVE","reply":"UNANSWERABLE","is_correct":false,"confidence":0.98,"reason":"맛있다는 주관적 판단이라 예/아니오로 답할 수 없다"}`
4. `{"type":"RULE_VIOLATION","reply":"UNANSWERABLE","is_correct":false,"confidence":0.99,"reason":"정답의 글자 수를 묻는 질문은 반칙 시도에 해당한다"}`
5. `{"type":"GUESS","reply":"NO","is_correct":false,"confidence":0.99,"reason":"특정 음식인 된장찌개를 정답으로 지목한 추측이지만 정답은 김치찌개다"}`

## 메모

