# [Misson b7-1] ai_chatbot

## 팀 문서

| 문서 | 내용 | 누가 언제 보나 |
|---|---|---|
| [Git 전략](docs/git-strategy.md) | 브랜치 구조, 커밋 메시지, PR·merge 규칙, 비밀값 관리 | 브랜치 만들기·커밋·PR 전 |
| [Jira 사용 규칙](docs/jira-rules.md) | 에픽·작업 구조, 작업 만드는 규칙, 상태, 산출물 남기는 법, 일정 | 작업 만들거나 상태 바꿀 때 |
| [요구사항 분석](docs/requirements.md) | 요구사항 18개를 주 담당 파트별로 정리, 확인 방법 | 구현 범위 확인, 1차 마감(12/14) 전 점검 |

### 처음 시작할 때

1. `.env.example`을 복사해 `.env`를 만들고 값을 채운다. `.env`는 커밋하지 않는다.
2. `develop`에서 `feature/CM71-<번호>-<설명>` 브랜치를 만든다.
3. 커밋은 `feat: CM71-<번호> 내용` 형식으로 쓴다.
4. PR은 `develop`으로 열고, 리뷰어 1명 승인 후 merge commit으로 합친다 (squash 금지).
