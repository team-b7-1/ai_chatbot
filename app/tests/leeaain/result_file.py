"""테스트 실행 결과를 app/tests/leeaain/results/ 에 md 파일로 남긴다.

파일명: <날짜>_<시각>_<종류>_<프롬프트 이름>_<모델>.md
    예: 2026-12-14_2110_manual_answer_turn_gpt-5.4-mini.md

프롬프트는 파일 하나를 고쳐 쓰므로 (docs/prompt-spec.md 2장), 어느 시점의 프롬프트로 돌렸는지는
결과 파일 안에 실행 시점의 git 커밋으로 남긴다.
"""

import hashlib
import re
import subprocess
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
RESULTS_DIR = Path(__file__).parent / "results"
PROMPT_DIR = ROOT / "app" / "llm" / "prompts"


def save_result(
    *,
    kind: str,              # "manual" | "cases"
    prompt_name: str,       # "answer_turn"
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
    prompt_file = PROMPT_DIR / f"{prompt_name}.txt"

    safe_model = re.sub(r"[^A-Za-z0-9._-]", "-", model)
    name = f"{started_at:%Y-%m-%d_%H%M}_{kind}_{prompt_name}_{safe_model}.md"
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    path = RESULTS_DIR / name

    title = "수동 테스트" if kind == "manual" else "테스트 케이스 실행"
    lines = [
        f"# {title} {started_at:%Y-%m-%d %H:%M}",
        "",
        f"- provider / 모델: {provider} / {model}",
        f"- 프롬프트: {prompt_name} ({_prompt_id(prompt_file)})",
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
    """프롬프트가 어느 시점의 것인지 남긴다: 실행 시점의 git 커밋과 파일 내용 해시.

    그 커밋을 체크아웃하면 같은 프롬프트로 다시 돌릴 수 있다.
    프롬프트 파일을 고치고 커밋하지 않은 채 돌렸으면 커밋만으로는 찾을 수 없어서 따로 표시한다.
    """
    digest = hashlib.sha256(prompt_file.read_bytes()).hexdigest()[:8]
    commit = _git("rev-parse", "--short", "HEAD")
    if not commit:
        return f"커밋 확인 실패, 내용 해시 {digest}"
    dirty = _git("status", "--porcelain", "--", str(prompt_file))
    note = ", 프롬프트 파일에 커밋하지 않은 수정 있음" if dirty else ""
    return f"실행 시점 커밋 {commit}{note}, 내용 해시 {digest}"


def _git(*args: str) -> str:
    """git 명령의 출력을 돌려준다. 실패하면 빈 문자열."""
    try:
        return subprocess.run(
            ["git", *args], cwd=ROOT, capture_output=True, text=True, timeout=5,
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def _json_word(value) -> str:
    return {True: "true", False: "false"}.get(value, str(value))


def _cell(value) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ")


def save_cases_result(
    *,
    prompt_name: str,
    provider: str,
    model: str,
    cases_file: Path,
    rows: list[dict],
    started_at: datetime | None = None,
) -> Path:
    """cases.jsonl 일괄 실행 결과를 남긴다. rows 한 줄의 모양:
    {"answer": str, "input": str, "expect": dict, "data": dict | None, "raw": str | None,
     "latency_ms": int | None, "error": str | None, "passed": bool}
    """
    started_at = started_at or datetime.now()
    prompt_file = PROMPT_DIR / f"{prompt_name}.txt"
    safe_model = re.sub(r"[^A-Za-z0-9._-]", "-", model)
    name = f"{started_at:%Y-%m-%d_%H%M}_cases_{prompt_name}_{safe_model}.md"
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    path = RESULTS_DIR / name

    passed = sum(1 for r in rows if r["passed"])
    latencies = [r["latency_ms"] for r in rows if r.get("latency_ms") is not None]
    lines = [
        f"# 테스트 케이스 실행 {started_at:%Y-%m-%d %H:%M}",
        "",
        f"- provider / 모델: {provider} / {model}",
        f"- 프롬프트: {prompt_name} ({_prompt_id(prompt_file)})",
        f"- 케이스 파일: {cases_file.relative_to(ROOT)} ({len(rows)}개, 케이스마다 1회 호출)",
        f"- 통과: {passed} / {len(rows)}",
    ]
    if latencies:
        lines.append(f"- 응답 시간: 평균 {sum(latencies) // len(latencies)}ms, 최대 {max(latencies)}ms")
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
