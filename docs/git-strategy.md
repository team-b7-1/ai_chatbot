# Git 전략

> Jira: CM71-20 · 작성: 신윤식 · 상태: 초안 (팀 확인 전)

이 문서는 저장소에서 브랜치를 만들고, 커밋하고, merge하는 규칙을 정한다.
과제 채점 항목인 "브랜치 전략", "PR 기반 merge", "팀원별 의미 있는 커밋 10회 이상"을 지키기 위한 규칙이다.

## 1. 브랜치 구조

| 브랜치 | 용도 | 직접 push |
|---|---|---|
| `main` | 최종 제출본. 마감 때 develop에서 한 번 merge | 금지 |
| `develop` | 매일 기능이 모이는 곳 | 금지 |
| `feature/CM71-<번호>-<짧은-설명>` | 작업 하나 = 브랜치 하나 | 본인만 |

- 브랜치 이름 예: `feature/CM71-31-signup-login`, `feature/CM71-35-chat-message-table`
- 버그 수정은 `fix/CM71-<번호>-<설명>`, 문서는 `docs/CM71-<번호>-<설명>`
- 영어 소문자와 `-`만 쓴다.

## 2. 작업 흐름

1. `develop`을 최신으로 받는다: `git switch develop && git pull`
2. Jira 작업 키로 브랜치를 만든다: `git switch -c feature/CM71-31-signup-login`
3. 작게 나눠 커밋하고, 하루 한 번 이상 push한다.
4. `develop`으로 PR을 연다. PR 제목에 Jira 키를 넣는다.
5. 리뷰어 1명 이상 승인 후 merge한다.
6. merge한 브랜치는 삭제한다.
7. 마감 때 PM이 `develop` → `main` PR을 연다.

## 3. 커밋 메시지

형식: `<종류>: CM71-<번호> <무엇을 했는지>`

| 종류 | 언제 |
|---|---|
| `feat` | 기능 추가 |
| `fix` | 버그 수정 |
| `docs` | 문서 |
| `refactor` | 동작은 같고 코드만 정리 |
| `test` | 테스트 |
| `chore` | 설정, 의존성, 빌드 |

예:

```
feat: CM71-31 회원가입 API 추가
fix: CM71-35 빈 메시지가 저장되는 문제 수정
docs: CM71-20 Git 전략 문서 추가
```

- "update", "fix", "수정" 같은 한 단어 메시지는 쓰지 않는다. 채점 때 의미 없는 커밋으로 보인다.
- 한 커밋에는 한 가지 변경만 담는다.

## 4. PR 규칙

- PR 제목: `[CM71-31] 회원가입·로그인 API`
- PR 본문은 템플릿(`.github/PULL_REQUEST_TEMPLATE.md`)을 채운다: 무엇을, 왜, 어떻게 확인했는지, 관련 Jira 키
- 리뷰어: 1명 이상. 같은 API를 주고받는 파트 사람을 우선 지정한다.
- 다른 파트 파일을 고칠 때는 반드시 PR로, 해당 파트 담당자를 리뷰어로 넣는다.
- PR은 작게. 하루 안에 리뷰할 수 있는 크기.

## 5. Merge 방식

- **Merge commit** 을 쓴다.
- **Squash merge는 금지**. 커밋이 하나로 합쳐져 팀원별 커밋 수가 줄어든다.

## 6. 브랜치 보호 (GitHub 설정)

`main`, `develop` 둘 다:

- Require a pull request before merging
- Require approvals: 1
- Allow squash merging 끄기 (Settings > General > Pull Requests)

## 7. 비밀값

- `.env`는 절대 커밋하지 않는다. `.gitignore`에 `.env`, `*.db`, `__pycache__/`를 첫 커밋 전에 넣는다.
- 필요한 키 이름은 `.env.example`에 값 없이 적는다.
- 키를 실수로 커밋했으면 지워도 Git 이력에 남는다. 바로 팀에 알리고 키를 폐기·재발급한다.

## 8. 커밋이 집계되게 하기

- 로컬 Git 이메일이 GitHub 계정 이메일과 같아야 커밋 수가 집계된다.
  ```
  git config user.email   # GitHub에 등록된 이메일인지 확인
  ```
- 다른 사람 대신 커밋하지 않는다.
- 12/12 중간 회의 때 GitHub Insights > Contributors로 팀원별 커밋 수를 확인한다.

## 팀 확인 필요

- [ ] 커밋 메시지 형식 (`feat: CM71-xx 내용`) 동의
- [ ] 리뷰어 수 1명 동의
- [ ] 각자 GitHub 아이디 공유, 저장소 초대 수락
