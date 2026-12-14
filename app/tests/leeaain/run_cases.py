"""app/tests/leeaain/cases.jsonl 의 입력을 하나씩 LLM에 보내고 기대값과 비교한다.

케이스마다 1회 호출한다. 기대값(expect)에 적힌 필드만 비교한다.
AI_PROVIDER=codyssey 이면 케이스 수만큼 실제 API를 호출하므로 사용량이 차감된다.
pytest가 자동으로 돌리지 않는다.

실행 (저장소 루트에서):
    .venv/bin/python app/tests/leeaain/run_cases.py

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

from app.llm.clients import AIError, get_llm_client  # noqa: E402
from app.llm.prompt_loader import build_user_message, render_system_prompt  # noqa: E402
from app.tests.leeaain.result_file import save_cases_result  # noqa: E402

CASES_FILE = Path(__file__).parent / "cases.jsonl"
TIMEOUT_SECONDS = 10.0  # 계약의 AI 타임아웃 (docs/api-spec.md 6장)
MAX_ERRORS_IN_A_ROW = 3  # 키·주소 문제일 때 케이스 전체를 헛돌지 않게 멈춘다


def main() -> int:
    load_dotenv(ROOT / ".env")
    version = os.environ.get("PROMPT_VERSION", "v1")
    provider = os.environ.get("AI_PROVIDER") or "mock"
    try:
        client = get_llm_client()
    except AIError as e:
        print(e)
        return 1

    cases = [json.loads(line) for line in CASES_FILE.read_text(encoding="utf-8").splitlines() if line.strip()]
    print(f"provider: {provider} · 모델: {client.model} · 프롬프트: answer_turn.{version} · 케이스 {len(cases)}개\n")

    started_at = datetime.now()
    rows: list[dict] = []
    errors_in_a_row = 0
    used_intent_compare = False

    for i, case in enumerate(cases, start=1):
        row = {"answer": case["answer"], "input": case["input"], "expect": case["expect"], "passed": False}
        system = render_system_prompt(case["answer"], case["category"], case["aliases"], version=version)
        try:
            result = client.complete(system, build_user_message(case["input"]), TIMEOUT_SECONDS)
        except AIError as e:
            row["error"] = str(e)
            errors_in_a_row += 1
            print(f"[{i:>2}] X  {case['answer']} · {case['input']} → 오류: {e}")
            rows.append(row)
            if errors_in_a_row >= MAX_ERRORS_IN_A_ROW:
                print(f"\n오류가 {MAX_ERRORS_IN_A_ROW}번 이어져 멈춥니다.")
                break
            continue
        errors_in_a_row = 0

        row["raw"] = result.text
        row["latency_ms"] = result.latency_ms
        try:
            data = json.loads(result.text)
            if not isinstance(data, dict):
                raise TypeError
        except (json.JSONDecodeError, TypeError):
            row["error"] = "형식 오류"
            print(f"[{i:>2}] X  {case['answer']} · {case['input']} → 형식 오류: {result.text}")
            rows.append(row)
            continue

        row["data"] = data
        if "type" not in data and "intent" in data:
            # v0처럼 type 없이 intent만 내는 프롬프트: 기대값의 type을 intent로 바꿔서 비교한다.
            row["expect"] = _expect_as_intent(case["expect"])
            used_intent_compare = True
        wrong = {k: data.get(k) for k, v in row["expect"].items() if data.get(k) != v}
        row["passed"] = not wrong
        mark = "O" if row["passed"] else "X"
        detail = "" if row["passed"] else f"  (기대와 다름: {wrong})"
        kind = data.get("type") or data.get("intent")
        print(f"[{i:>2}] {mark}  {case['answer']} · {case['input']} → {kind} / {data.get('reply')} / {data.get('is_correct')}  {result.latency_ms}ms{detail}")
        rows.append(row)

    passed = sum(1 for r in rows if r["passed"])
    print(f"\n통과: {passed} / {len(rows)}")
    if provider != "mock" and rows:
        path = save_cases_result(
            prompt_name="answer_turn", prompt_version=version, provider=provider, model=client.model,
            cases_file=CASES_FILE, rows=rows, started_at=started_at,
            note=(
                "이 프롬프트는 type 없이 intent만 낸다. 기대값의 type을 intent로 바꿔 비교했다 "
                "(GUESS → guess, 그 밖 → question). 답변 불가의 사유 구분은 비교하지 못한다."
                if used_intent_compare else None
            ),
        )
        print(f"결과 저장: {path.relative_to(ROOT)}")
    return 0 if passed == len(cases) else 1


def _expect_as_intent(expect: dict) -> dict:
    """{"type": "GUESS", ...} → {"intent": "guess", ...}. 답변 불가 유형은 모두 question이다."""
    converted = {}
    for key, value in expect.items():
        if key == "type":
            converted["intent"] = "guess" if value == "GUESS" else "question"
        else:
            converted[key] = value
    return converted


if __name__ == "__main__":
    sys.exit(main())
