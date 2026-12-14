"""테스트 실행 결과를 app/tests/leeaain/results/ 에 md 파일로 남긴다.

파일명: <날짜>_<시각>_<종류>_<프롬프트 이름.버전>_<모델>.md
    예: 2026-12-12_0345_manual_answer_turn.v1_gpt-5.4-mini.md
"""

import hashlib
import re
import subprocess
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
RESULTS_DIR = Path(__file__).parent / "results"
PROMPT_DIR = ROOT / "app" / "ai" / "prompts"


def save_result(
    *,
    kind: str,              # "manual" | "cases"
    prompt_name: str,       # "answer_turn"
    prompt_version: str,    # "v1"
    provider: str,
    model: str,
    answer: str,
    category: str,
    aliases: list[str],
    records: list[dict],
    started_at: datetime | None = None,
) -> Path:
    """records 한 줄의 모양:
    {"input": str, "raw": str | None, "data": dict | None,
     "latency_ms": int | None, "error": str | None}
    """
    started_at = started_at or datetime.now()
    prompt_file = PROMPT_DIR / f"{prompt_name}.{prompt_version}.txt"

    safe_model = re.sub(r"[^A-Za-z0-9._-]", "-", model)
    name = f"{started_at:%Y-%m-%d_%H%M}_{kind}_{prompt_name}.{prompt_version}_{safe_model}.md"
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    path = RESULTS_DIR / name

    title = "수동 테스트" if kind == "manual" else "테스트 케이스 실행"
    lines = [
        f"# {title} {started_at:%Y-%m-%d %H:%M}",
        "",
        f"- provider / 모델: {provider} / {model}",
        f"- 프롬프트: {prompt_name}.{prompt_version} ({_prompt_id(prompt_file)})",
        f"- 정답: {answer} ({category}), 동의어: {', '.join(aliases) if aliases else '없음'}",
        "",
        "| # | 입력 | type | reply | is_correct | confidence | 응답 시간 | reason |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for i, r in enumerate(records, start=1):
        data = r.get("data")
        latency = f'{r["latency_ms"]}ms' if r.get("latency_ms") is not None else "-"
        if data:
            cells = [
                data.get("type"),
                data.get("reply"),
                _json_word(data.get("is_correct")),
                data.get("confidence"),
                latency,
                data.get("reason"),
            ]
        else:
            cells = ["-", "-", "-", "-", latency, f'오류: {r.get("error") or "형식 오류"}']
        lines.append(f'| {i} | {_cell(r["input"])} | ' + " | ".join(_cell(c) for c in cells) + " |")

    lines += ["", "## 원본 응답", ""]
    for i, r in enumerate(records, start=1):
        lines.append(f'{i}. `{r["raw"]}`' if r.get("raw") else f'{i}. (응답 없음: {r.get("error")})')

    lines += ["", "## 메모", "", ""]
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def _prompt_id(prompt_file: Path) -> str:
    """프롬프트 파일이 어느 시점의 것인지 남긴다: 내용 해시와 마지막 커밋."""
    digest = hashlib.sha256(prompt_file.read_bytes()).hexdigest()[:8]
    try:
        commit = subprocess.run(
            ["git", "log", "-1", "--format=%h", "--", str(prompt_file)],
            cwd=ROOT, capture_output=True, text=True, timeout=5,
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        commit = ""
    return f"내용 해시 {digest}, {'커밋 ' + commit if commit else '커밋 전'}"


def _json_word(value) -> str:
    return {True: "true", False: "false"}.get(value, str(value))


def _cell(value) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ")


def save_cases_result(
    *,
    prompt_name: str,
    prompt_version: str,
    provider: str,
    model: str,
    cases_file: Path,
    rows: list[dict],
    started_at: datetime | None = None,
    note: str | None = None,
) -> Path:
    """cases.jsonl 일괄 실행 결과를 남긴다. rows 한 줄의 모양:
    {"answer": str, "input": str, "expect": dict, "data": dict | None, "raw": str | None,
     "latency_ms": int | None, "error": str | None, "passed": bool}
    """
    started_at = started_at or datetime.now()
    prompt_file = PROMPT_DIR / f"{prompt_name}.{prompt_version}.txt"
    safe_model = re.sub(r"[^A-Za-z0-9._-]", "-", model)
    name = f"{started_at:%Y-%m-%d_%H%M}_cases_{prompt_name}.{prompt_version}_{safe_model}.md"
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    path = RESULTS_DIR / name

    passed = sum(1 for r in rows if r["passed"])
    latencies = [r["latency_ms"] for r in rows if r.get("latency_ms") is not None]
    lines = [
        f"# 테스트 케이스 실행 {started_at:%Y-%m-%d %H:%M}",
        "",
        f"- provider / 모델: {provider} / {model}",
        f"- 프롬프트: {prompt_name}.{prompt_version} ({_prompt_id(prompt_file)})",
        f"- 케이스 파일: {cases_file.relative_to(ROOT)} ({len(rows)}개, 케이스마다 이전 기록 없이 1회 호출)",
        f"- 통과: {passed} / {len(rows)}",
    ]
    if latencies:
        lines.append(f"- 응답 시간: 평균 {sum(latencies) // len(latencies)}ms, 최대 {max(latencies)}ms")
    if note:
        lines.append(f"- 비교 방식: {note}")
    lines += [
        "",
        "| # | 정답 | 입력 | 기대 | 결과 | 통과 | 응답 시간 | reason |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for i, r in enumerate(rows, start=1):
        data = r.get("data")
        latency = f'{r["latency_ms"]}ms' if r.get("latency_ms") is not None else "-"
        got = _summary(data, r["expect"].keys()) if data else f'오류: {r.get("error") or "형식 오류"}'
        reason = data.get("reason") if data else "-"
        cells = [r["answer"], r["input"], _summary(r["expect"], r["expect"].keys()), got,
                 "O" if r["passed"] else "**X**", latency, reason]
        lines.append(f"| {i} | " + " | ".join(_cell(c) for c in cells) + " |")

    lines += ["", "## 원본 응답", ""]
    for i, r in enumerate(rows, start=1):
        lines.append(f'{i}. `{r["raw"]}`' if r.get("raw") else f'{i}. (응답 없음: {r.get("error")})')

    lines += ["", "## 메모", "", ""]
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def _summary(data: dict, keys) -> str:
    """기대값에 있는 필드만 같은 순서로 보여 준다: QUESTION / YES / false"""
    return " / ".join(_json_word(data.get(k)) for k in keys)
