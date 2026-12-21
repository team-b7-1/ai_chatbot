# 요구사항 구현 체크리스트

> Jira: CM71-9 · 작성: 신윤식 · 점검일: 2026-12-21
> 기준: 과제 명세 "웹 기반 AI 챗봇 서비스 개발 프로젝트", 배포 중인 서비스와 `main` 브랜치

과제 명세의 요구사항을 하나씩 구현과 대조했다. 요구사항 ID는 [요구사항 분석](requirements.md)과 같다.
모든 항목은 실제 코드, 배포된 서비스, 저장소 이력으로 확인했다.

## 1. 최종 결과물

- [x] **FastAPI 웹 챗봇 서비스 1개**: 백엔드 `app/main.py`(FastAPI), 프론트 Flutter 웹
- [x] **로그인 상태에서 웹 페이지로 텍스트 질문 입력**: 게임판 화면의 질문 입력칸 (`front/lib/screens/game_board_screen.dart`)
- [x] **서버가 질문을 받아 AI API를 호출해 응답 생성**: `POST /api/games/{game_id}/messages`, `app/llm/answer_turn.py`
- [x] **AI 응답이 웹 화면에 표시**: 같은 게임판 화면의 대화 목록
- [x] **외부 네트워크에서 접속 가능한 URL**: 프론트 https://cm71.unbrdn.me, API https://cm71-api.unbrdn.me (`/api/health` 200)
- [x] **GitHub 저장소 링크**: https://github.com/team-b7-1/ai_chatbot

### README / 기술 문서

| 산출물 항목 | 위치 | 확인 |
|---|---|---|
| 프로젝트 개요 (문제 정의, 타겟 사용자, 핵심 시나리오) | [README 1장](../README.md#1-프로젝트-개요) | [x] |
| 시스템 구조 (아키텍처, 주요 컴포넌트 역할) | [README 2장](../README.md#2-시스템-구조) | [x] |
| API 명세 (요청·응답 예시) | [README 3장](../README.md#3-api-명세), [API 명세](api-spec.md) | [x] |
| DB 구조 (테이블·필드 설명) | [README 4장](../README.md#4-db-구조) | [x] |
| 배포·실행 방법 (환경 변수 설정 포함) | [README 5·6장](../README.md#5-실행-방법), [서버 배포](../deploy/README.md) | [x] |
| 팀 구성원 역할과 개인별 작업 요약 | [README 11장](../README.md#11-팀-구성과-개인별-작업) | [x] |
| 민감정보 관리 (.env 예시, .gitignore) | [README 7장](../README.md#7-민감정보-관리), `.env.example` | [x] |
| DB 확인 가이드 (아래 중 1개 이상) | [README 8장](../README.md#8-db-확인-가이드) | [x] |

DB 확인 가이드는 세 가지를 모두 제공한다.

- [x] 로그 조회 API와 예시 요청: 내 게임 목록·상세 API, 관리자 API 11~14번
- [x] 관리자 로그 확인 화면: 사용자 목록, 사용자별 게임 기록과 대화 보기, AI 호출 로그 (판단·근거·사유)
- [x] 확인용 SQL: README 8장의 `game_messages` 조회 SQL

## 2. 기능 요구사항

### 2-1. 웹 UI

- [x] **REQ-01 질문 입력 웹 페이지**: 게임판 화면
- [x] **REQ-01 질문 후 응답을 같은 화면에서 확인**: 보낸 질문과 AI 답이 같은 대화 목록에 이어 붙는다

### 2-2. 사용자 인증과 접근 제어

- [x] **REQ-02 회원가입·로그인**: `POST /api/auth/signup`, `POST /api/auth/login` (JWT 24시간, 비밀번호는 Argon2 해시). 같은 이메일로 다시 가입하면 `409 EMAIL_TAKEN`
- [x] **REQ-03 로그인 여부에 따른 기능 구분**: 토큰이 없으면 게임·카테고리·전적 API가 `401`, 화면은 로그인으로 이동
- [x] **REQ-03 챗봇 질문·응답은 로그인 사용자만**: 토큰 없이 `POST /api/games/{game_id}/messages`를 부르면 `401` (배포 서버에서 확인)
- [x] **REQ-17 관리자와 일반 사용자 구분**: 관리자 API는 일반 계정이면 `403 FORBIDDEN` (`app/deps.py`)

### 2-3. AI 챗봇 처리

- [x] **서버가 질문을 받아 AI API 호출**: `app/services/messages.py`가 `answer_turn`을 부른다
- [x] **REQ-04 AI 호출은 서버에서만, 키 노출 없음**: 키는 서버 `.env`에만 있고, 브라우저에는 `intent`·`reply` 등 결과만 간다
- [x] **REQ-05 문맥 유지 전략**: 같은 게임의 이전 문답(history)을 DB에서 읽어 AI 호출에 함께 넘긴다 (PR #48, #49)

### 2-4. 대화 로그 저장과 조회·추적

- [x] **REQ-06 질문과 AI 응답을 DB에 누적 저장**: `game_messages` 테이블
- [x] **최소 추적 필드**: 사용자 식별(`games.user_id`로 연결), 생성 시각, 질문, 응답. `request_id`도 함께 저장
- [x] **REQ-07 사용자 기준 로그 조회·추적**: 내 게임 목록·상세 API와 화면, 관리자 사용자별 게임 기록·대화 보기, 확인용 SQL

### 2-5. 운영과 유지보수

- [x] **REQ-08 서버 로그 이벤트**: 같은 `request_id`로 묶인 JSON 한 줄 로그

  | 명세의 이벤트 | 서버 로그 이벤트 |
  |---|---|
  | 요청 수신 | `request_received` |
  | AI 호출 | `ai_call_start` |
  | AI 응답 수신 또는 실패 | `ai_call_success`, `ai_call_fail` (실패 사유 `detail` 포함) |
  | DB 저장 성공·실패 | `db_save_success`, `db_save_fail` (게임이 그사이 끝나면 `db_save_skipped`) |

- [x] **REQ-09 AI 실패·타임아웃에도 서비스 유지**: AI 오류는 예외로 받아 응답으로 바꾸고 서버는 계속 동작한다. 실패하면 질문 횟수도 줄지 않는다
- [x] **REQ-09 사용자에게 오류 안내**: 시간 초과 `504 AI_TIMEOUT`, 그 밖의 실패 `502 AI_ERROR`, 메시지와 `request_id`를 응답하고 화면에 안내 문구를 띄운다
- [x] **REQ-10 입력 검증**: 질문은 앞뒤 공백을 지운 뒤 1~100자 (`app/routers/games.py`), 화면에서도 같은 규칙으로 전송을 막는다 (`front/lib/policy.dart`). 이메일·비밀번호·닉네임 형식도 검사한다

### 2-6. 배포와 접근성

- [x] **REQ-12 평가 시점에 외부에서 접속 가능**: 프론트는 Cloudflare Pages, API는 오라클 VM을 Cloudflare Tunnel로 공개
- [x] **배포·실행 방법과 환경 변수 설정 문서화**: README 5·6장, [서버 배포](../deploy/README.md)

### 2-7. 협업과 형상관리

- [x] **REQ-14 브랜치 전략**: `main`(제출본·서버) / `develop`(개발) 분리 ([Git 전략](git-strategy.md))
- [x] **REQ-14 기능 단위 작업 브랜치**: `feature/`, `fix/`, `docs/`, `chore/` 브랜치
- [x] **REQ-14 PR 기반 merge 기록**: 모든 변경을 PR과 merge commit으로 반영 (squash 사용 안 함)
- [x] **REQ-15 팀원별 의미 있는 커밋 10회 이상**: 2026-12-21 기준 merge commit 제외 신윤식 35, 이아인 32, 김병현 30, 이나현 24, 최정윤 18
- [x] **REQ-16 팀 역할·개인별 작업 요약이 Git 이력과 맞음**: README 11장에 PR 번호와 함께 정리

## 3. 개발 환경

- [x] **Python과 FastAPI로 구현**: `requirements.txt`, `app/`
- [x] **REQ-11 SQLite, 평가자가 연결·조회 가능**: 서버 DB `/data/app.db`. README 8장의 API·관리자 화면·SQL로 조회하고, 서버에서는 읽기 전용 `sqlite-web` 도구로 볼 수 있다

## 4. 제약 사항

### 민감정보와 설정

- [x] **REQ-13 키·비밀번호를 코드와 문서에 쓰지 않음**: 저장소에는 값이 빈 `.env.example`만 있다
- [x] **모든 민감정보는 환경 변수로**: `JWT_SECRET_KEY`, `ADMIN_PASSWORD`, `GEMINI_API_KEY`, `CODYSSEY_OPENAI_API_KEY`, `TUNNEL_TOKEN` 등. 프론트 배포 토큰은 GitHub Secrets
- [x] **`.env`를 `.gitignore`에 등록**: `.env`, `.env.*`, `*.db`, `*.sqlite3`
- [x] **README에 환경 변수 키 목록과 설정 방법**: README 6장

### 운영 안정성

- [x] **AI 호출 타임아웃**: 재시도를 포함해 전체 10초 (`app/llm/answer_turn.py`의 `TIMEOUT_SECONDS`)
- [x] **실패하면 사용자에게 오류 안내**: 2-5의 REQ-09와 같음
- [x] **요청 수신, AI 호출·응답, DB 저장 성공·실패 로그**: 2-5의 REQ-08과 같음

### 협업 규칙

- [x] **PR 기반 merge, 브랜치·PR 기록 보존**: 2-7과 같음
- [x] **팀원별 의미 있는 커밋 10회 이상**: 2-7과 같음
- [x] **기술 문서에 역할과 개인별 작업 요약**: README 11장

## 5. 과제 목표 (설명할 수 있어야 하는 것)

- [x] FastAPI 서비스 구성 흐름: [README 2장](../README.md#2-시스템-구조)
- [x] 회원가입·로그인과 접근 제어의 이유와 방식: README 2·3장
- [x] 질문 수신, AI 호출, 응답 반환, 대화 로그 저장 파이프라인: README 2장, [API 명세](api-spec.md)
- [x] 대화 로그 누적 저장과 사용자 기준 조회 설계: README 4·8장
- [x] AI 실패·타임아웃 처리와 로그로 원인 추적: README 9장, [문제 해결 기록](troubleshooting.md)
- [x] 브랜치 전략, PR 협업, 문서화: README 10장, [Git 전략](git-strategy.md), [Jira 사용 규칙](jira-rules.md)
