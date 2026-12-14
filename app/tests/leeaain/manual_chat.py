"""프롬프트를 LLM에 보내 보는 수동 테스트.

정답을 "김치찌개"(음식)로 고정하고, 입력을 최대 5번 주고받는다.
입력마다 따로 묻는다. 이전 문답은 LLM에 보내지 않는다.
AI_PROVIDER=codyssey 이면 실제 API를 호출하므로 키가 필요하고 사용량이 차감된다.
pytest가 자동으로 돌리지 않는다.

실행 (저장소 루트에서):
    .venv/bin/python app/tests/leeaain/manual_chat.py                    # 직접 입력
    .venv/bin/python app/tests/leeaain/manual_chat.py "매워?" "국물 있어?"   # 입력을 인자로 전달
    AI_PROVIDER=mock .venv/bin/python app/tests/leeaain/manual_chat.py    # 키 없이 가짜 응답으로

.env 에서 읽는 값:
    AI_PROVIDER     mock (기본) | codyssey
    AI_MODEL, CODYSSEY_OPENAI_API_KEY, CODYSSEY_OPENAI_BASE_URL  (codyssey일 때)
    PROMPT_VERSION  선택. 기본 v1

결과는 app/tests/leeaain/results/ 에 md 파일로 저장된다 (mock 실행은 저장하지 않는다).
"""

import json
import os
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv  # noqa: E402

from app.llm.clients import AIError, AITimeoutError, get_llm_client  # noqa: E402
from app.llm.prompt_loader import build_user_message, render_system_prompt  # noqa: E402
from app.tests.leeaain.result_file import save_result  # noqa: E402

ANSWER = "김치찌개"
CATEGORY = "음식"
ALIASES: list[str] = []
MAX_TURNS = 5
TIMEOUT_SECONDS = 10.0  # 계약의 AI 타임아웃 (docs/api-spec.md 6장)

SCREEN_TEXT = {"YES": "예", "NO": "아니오", "UNANSWERABLE": "답변 불가"}


def main() -> int:
    load_dotenv(ROOT / ".env")
    version = os.environ.get("PROMPT_VERSION", "v1")
    system = render_system_prompt(ANSWER, CATEGORY, ALIASES, version=version)

    try:
        client = get_llm_client()
    except AIError as e:
        print(e)
        return 1

    scripted = sys.argv[1:]
    use_args = bool(scripted)
    turns = 0  # 답을 받은 횟수. 오류와 형식 오류는 세지 않는다
    records: list[dict] = []  # 오류를 포함한 모든 시도. 결과 파일에 남긴다
    started_at = datetime.now()

    def finish(code: int) -> int:
        if provider != "mock" and records:
            path = save_result(
                kind="manual", prompt_name="answer_turn", prompt_version=version,
                provider=provider, model=client.model,
                answer=ANSWER, category=CATEGORY, aliases=ALIASES,
                records=records, started_at=started_at,
            )
            print(f"결과 저장: {path.relative_to(ROOT)}")
        return code

    provider = os.environ.get("AI_PROVIDER") or "mock"
    print(f"정답: {ANSWER} ({CATEGORY}) · provider: {provider} · 모델: {client.model} · 프롬프트: answer_turn.{version}")
    print(f"입력을 최대 {MAX_TURNS}번 주고받습니다. 그만하려면 q\n")

    while turns < MAX_TURNS:
        turn = turns + 1
        if use_args:
            if not scripted:
                break  # 인자로 받은 입력을 다 썼다
            user_input = scripted.pop(0)
            print(f"[{turn}/{MAX_TURNS}] 입력> {user_input}")
        else:
            try:
                user_input = input(f"[{turn}/{MAX_TURNS}] 입력> ").strip()
            except EOFError:
                break
        if user_input.lower() == "q":
            break
        if not user_input:
            continue

        try:
            result = client.complete(system, build_user_message(user_input), TIMEOUT_SECONDS)
        except AITimeoutError as e:
            records.append({"input": user_input, "error": str(e)})
            continue
        except AIError as e:
            records.append({"input": user_input, "error": str(e)})
            if use_args:
                return finish(1)  # 같은 오류가 반복되지 않게 멈춘다
            continue

        print(f"  LLM 응답 ({result.latency_ms}ms, {result.model}): {result.text}")
        try:
            data = json.loads(result.text)
            reply = data["reply"]
            is_correct = data["is_correct"]
        except (json.JSONDecodeError, KeyError, TypeError):
            print("  형식 오류: 답변 형식의 JSON이 아닙니다. 횟수에 세지 않음.\n")
            records.append({"input": user_input, "raw": result.text, "latency_ms": result.latency_ms, "error": "형식 오류"})
            continue

        records.append({"input": user_input, "raw": result.text, "data": data, "latency_ms": result.latency_ms})

        if data.get("type") == "GUESS" and is_correct is True:
            print("  화면에 보일 답: 정답입니다!\n")
            print(f"{turn}번 만에 정답을 맞혔습니다.")
            return finish(0)

        print(f"  화면에 보일 답: {SCREEN_TEXT.get(reply, f'(정해지지 않은 값: {reply})')}\n")
        turns += 1

    print(f"끝. 주고받은 횟수: {turns}")
    return finish(0)


if __name__ == "__main__":
    sys.exit(main())
