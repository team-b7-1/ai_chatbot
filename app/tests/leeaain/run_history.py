"""이전 문답(history)을 함께 보낼 때와 안 보낼 때의 판정을 비교한다 (CM71-89).

app/tests/leeaain/case_history.jsonl 의 게임을 seq 순서대로 묻는다. 두 방식으로 각각 실행한다.
    before  이번 입력만 보낸다 (지금 방식)
    after   같은 게임에서 앞서 성공한 문답을 모두 함께 보낸다. 답은 LLM이 실제로 낸 값이다
호출이 실패하면 5초, 20초, 60초 뒤에 다시 시도한다. 그래도 실패한 질문은 history에 넣지 않고 다음으로 넘어간다.
형식 오류는 answer_turn과 같이 1회 재시도한다.
질문 40개 × 2방식 × --runs 번 호출하므로 사용량이 차감된다. pytest가 자동으로 돌리지 않는다.

실행 (저장소 루트에서):
    .venv/bin/python app/tests/leeaain/run_history.py --runs 10
    .venv/bin/python app/tests/leeaain/run_history.py --runs 10 --pause 4.5        분당 호출 한도(429)에 걸릴 때
    .venv/bin/python app/tests/leeaain/run_history.py --runs 10 --resume <jsonl 파일>   중간에 멈춘 실행을 이어서
    .venv/bin/python app/tests/leeaain/run_history.py --report <jsonl 파일>             md 파일만 다시 만들기
    .venv/bin/python app/tests/leeaain/run_history.py --report <jsonl 파일> --upto 5    5회차까지만 정리

질문 하나를 끝낼 때마다 results/ 의 jsonl 파일에 한 줄씩 붙이고, 끝나면 같은 이름의 md 파일로 정리한다.
"""

import argparse
import hashlib
import json
import statistics
import subprocess
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from app.llm.answer_turn import MAX_ATTEMPTS, TIMEOUT_SECONDS, _parse, _to_contract  # noqa: E402
from app.llm.clients import AIError, AITimeoutError, get_llm_client  # noqa: E402
from app.llm.clients.base import AIFormatError  # noqa: E402
from app.llm.prompt_loader import PROMPT_DIR, build_user_message, render_system_prompt  # noqa: E402

CASES_FILE = Path(__file__).parent / "case_history.jsonl"
RESULTS_DIR = Path(__file__).parent / "results"
MODES = ("before", "after")
RETRY_WAITS = (5, 20, 60)  # 호출 실패(503, 429 등) 뒤 다시 시도하기 전에 기다리는 초
PAUSE_SECONDS = 0.5  # 호출 사이 간격. 분당 호출 한도에 덜 걸리게 한다
MAX_ERRORS_IN_A_ROW = 5  # 키·한도 문제일 때 전체를 헛돌지 않게 멈춘다
FOLLOW_UP_SEQS = {3, 6, 9, 11, 14}  # 앞 문답을 알아야 답할 수 있는 질문


def main() -> int:
    parser = argparse.ArgumentParser(description="history를 넣기 전후의 판정을 비교한다.")
    parser.add_argument("--runs", type=int, default=10, help="방식마다 전체 질문을 반복할 횟수 (기본 10)")
    parser.add_argument("--resume", type=Path, help="이어서 실행할 jsonl 파일")
    parser.add_argument("--report", type=Path, help="이 jsonl 파일로 md 파일만 다시 만든다")
    parser.add_argument("--upto", type=int, help="--report와 함께: 이 회차까지만 정리한다 (중간에 멈춘 실행에서 두 방식의 질문 수를 맞출 때)")
    parser.add_argument("--out-dir", type=Path, default=RESULTS_DIR, help="결과를 둘 폴더")
    parser.add_argument("--pause", type=float, default=PAUSE_SECONDS, help="호출 사이에 쉬는 초 (분당 호출 한도가 낮으면 늘린다)")
    args = parser.parse_args()

    if args.report:
        print(f"결과 저장: {write_report(args.report, args.upto)}")
        return 0

    try:
        client = get_llm_client()
    except AIError as e:
        print(e)
        return 1

    games = _load_games()
    total = sum(len(cases) for cases in games.values())
    if args.resume:
        raw_file = args.resume
        done = _keep_finished_games(raw_file, games)
    else:
        args.out_dir.mkdir(parents=True, exist_ok=True)
        raw_file = args.out_dir / f"{datetime.now():%Y-%m-%d_%H%M}_history_answer_turn_{client.model}.jsonl"
        done = set()
        _append(raw_file, {"meta": {
            "started_at": datetime.now().isoformat(timespec="seconds"), "model": client.model,
            "runs": args.runs, "prompt": _prompt_id(), "cases_file": CASES_FILE.name,
        }})
    print(f"모델: {client.model} · 게임 {len(games)}판 · 질문 {total}개 × {len(MODES)}방식 × {args.runs}번")
    print(f"기록 파일: {raw_file}\n")

    errors_in_a_row = 0
    for run in range(1, args.runs + 1):
        # 방식을 번갈아 실행한다. 시간대에 따른 서버 혼잡이 한쪽에만 몰리지 않게 한다.
        for mode in MODES:
            for game, cases in games.items():
                if (run, mode, game) in done:
                    continue
                history: list[dict] = []
                marks = ""
                for case in cases:
                    system = render_system_prompt(case["answer"], case["category"], case["aliases"])
                    sent_history = history if mode == "after" else None
                    record = _ask(client, system, build_user_message(case["input"], sent_history))
                    record.update(
                        run=run, mode=mode, game=game, seq=case["seq"], input=case["input"],
                        expect=case["expect"], history_len=len(sent_history or []),
                    )
                    record["passed"] = _passed(record)
                    _append(raw_file, record)

                    if record["status"] == "ok":
                        errors_in_a_row = 0
                        marks += "O" if record["passed"] else "X"
                        # 실제 게임처럼 성공한 문답만 쌓는다. 값은 answer_turn이 돌려줄 reply다.
                        history.append({"question": case["input"], "answer": record["contract"]["reply"]})
                    else:
                        errors_in_a_row += 1
                        marks += "E"
                    if errors_in_a_row >= MAX_ERRORS_IN_A_ROW:
                        print(f"[{run:>2}] {mode:<6} {cases[0]['answer']} {marks}")
                        print(f"\n오류가 {MAX_ERRORS_IN_A_ROW}번 이어져 멈춥니다. --resume {raw_file} 로 이어서 실행할 수 있습니다.")
                        print(f"결과 저장: {write_report(raw_file)}")
                        return 1
                    time.sleep(args.pause)
                print(f"[{run:>2}] {mode:<6} {cases[0]['answer']} {marks}")

    print(f"\n결과 저장: {write_report(raw_file)}")
    return 0


# ---------------------------------------------------------------------------
# 실행
# ---------------------------------------------------------------------------


def _load_games() -> dict[int, list[dict]]:
    """case_history.jsonl 을 game 번호별로 묶고 seq 순서로 정렬한다."""
    games: dict[int, list[dict]] = defaultdict(list)
    for line in CASES_FILE.read_text(encoding="utf-8").splitlines():
        if line.strip():
            case = json.loads(line)
            games[case["game"]].append(case)
    return {game: sorted(cases, key=lambda c: c["seq"]) for game, cases in sorted(games.items())}


def _ask(client, system: str, user_message: str) -> dict:
    """질문 하나의 결과를 돌려준다. answer_turn처럼 형식 오류면 1회 더 부른다.

    돌려주는 dict:
        status         ok | format_error (재시도 후에도 형식 오류) | error (호출 실패)
        format_errors  형식 오류가 난 횟수
        api_errors     호출 실패가 난 횟수 (다시 시도해서 성공한 것 포함)
        timeouts       그중 시간 초과 횟수
        성공이면 raw, latency_ms, data(LLM 응답 그대로), contract(answer_turn이 돌려줄 값)
    """
    record: dict = {"status": "format_error", "format_errors": 0, "api_errors": 0, "timeouts": 0}
    for _ in range(MAX_ATTEMPTS):
        result = _complete(client, system, user_message, record)
        if result is None:
            record["status"] = "error"
            break
        record["raw"], record["latency_ms"] = result.text, result.latency_ms
        try:
            record["data"] = _parse(result.text)
            record["contract"] = _to_contract(record["data"], result.model, result.latency_ms)
        except AIFormatError as e:
            record["format_errors"] += 1
            record["format_error"] = str(e)
            continue
        record["status"] = "ok"
        break
    return record


def _complete(client, system: str, user_message: str, record: dict):
    """LLM을 부른다. 실패하면 기다렸다가 다시 시도하고, 끝까지 실패하면 None을 돌려준다."""
    for wait in (0, *RETRY_WAITS):
        if wait:
            time.sleep(wait)
        try:
            return client.complete(system, user_message, TIMEOUT_SECONDS)
        except AIError as e:
            record["api_errors"] += 1
            record["timeouts"] += isinstance(e, AITimeoutError)
            record["error"] = str(e)
    return None


def _passed(record: dict) -> bool:
    """기대값에 적힌 필드가 LLM 응답과 모두 같으면 True (run_cases.py와 같은 기준)."""
    data = record.get("data")
    return bool(data) and all(data.get(key) == value for key, value in record["expect"].items())


def _append(path: Path, record: dict) -> None:
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def _keep_finished_games(raw_file: Path, games: dict[int, list[dict]]) -> set:
    """이어서 실행할 때: 20문항을 다 끝낸 (run, 방식, 게임)만 남기고 중간에 끊긴 게임의 줄은 지운다."""
    meta, records = _read(raw_file)
    by_game: dict[tuple, list[dict]] = defaultdict(list)
    for record in records:
        by_game[(record["run"], record["mode"], record["game"])].append(record)
    done = {key for key, rows in by_game.items() if len(rows) == len(games[key[2]])}
    kept = [json.dumps({"meta": meta}, ensure_ascii=False)]
    kept += [json.dumps(r, ensure_ascii=False) for r in records if (r["run"], r["mode"], r["game"]) in done]
    raw_file.write_text("\n".join(kept) + "\n", encoding="utf-8")
    return done


def _read(raw_file: Path) -> tuple[dict, list[dict]]:
    meta, records = {}, []
    for line in raw_file.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if "meta" in row:
            meta = row["meta"]
        else:
            records.append(row)
    return meta, records


def _prompt_id() -> str:
    """프롬프트가 어느 시점의 것인지 남긴다: 실행 시점의 git 커밋과 파일 내용 해시."""
    prompt_file = PROMPT_DIR / "answer_turn.txt"
    digest = hashlib.sha256(prompt_file.read_bytes()).hexdigest()[:8]
    try:
        commit = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True, timeout=5,
        ).stdout.strip()
        dirty = subprocess.run(
            ["git", "status", "--porcelain", "--", str(prompt_file)], cwd=ROOT, capture_output=True, text=True, timeout=5,
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return f"커밋 확인 실패, 내용 해시 {digest}"
    note = ", 프롬프트 파일에 커밋하지 않은 수정 있음" if dirty else ""
    return f"실행 시점 커밋 {commit}{note}, 내용 해시 {digest}"


# ---------------------------------------------------------------------------
# 결과 정리 (md)
# ---------------------------------------------------------------------------


def write_report(raw_file: Path, upto: int | None = None) -> Path:
    meta, records = _read(raw_file)
    if upto:
        records = [r for r in records if r["run"] <= upto]
    included = f"1~{upto}회차만 정리" if upto else "기록된 회차 모두 정리"
    by_mode = {mode: [r for r in records if r["mode"] == mode] for mode in MODES}
    lines = [
        "# history 넣기 전후 비교 (CM71-89)",
        "",
        f"- 실행 시작: {meta.get('started_at', '?')}",
        f"- 모델: {meta.get('model', '?')}",
        f"- 프롬프트: answer_turn ({meta.get('prompt', '?')})",
        f"- 질문 파일: {meta.get('cases_file', '?')}",
        f"- 반복: 방식마다 {meta.get('runs', '?')}번 계획, {included} (질문: before {len(by_mode['before'])}개, after {len(by_mode['after'])}개)",
        "- before: 이번 입력만 보냄. after: 같은 게임에서 앞서 성공한 문답을 모두 함께 보냄 (답은 LLM이 실제로 낸 값)",
        "- 기대값 일치: case_history.jsonl 의 expect에 적힌 필드가 LLM 응답과 모두 같은 것. 분모는 답이 나온 질문",
        "",
        "## 요약",
        "",
        "| 보는 것 | before | after |",
        "|---|---|---|",
    ]
    rows = [
        ("질문 수", lambda rs: str(len(rs))),
        ("답이 나온 질문", lambda rs: _rate(_count(rs, "ok"), len(rs))),
        ("형식 오류가 난 횟수 (AI_INVALID_RESPONSE)", lambda rs: _per(sum(r["format_errors"] for r in rs), len(rs))),
        ("└ 재시도 후에도 형식 오류로 끝난 질문", lambda rs: _rate(_count(rs, "format_error"), len(rs))),
        ("호출 실패가 난 횟수 (503, 429, 시간 초과 등)", lambda rs: _per(sum(r["api_errors"] for r in rs), len(rs))),
        ("└ 그중 시간 초과", lambda rs: str(sum(r["timeouts"] for r in rs))),
        ("└ 다시 시도해도 실패로 끝난 질문", lambda rs: _rate(_count(rs, "error"), len(rs))),
        ("기대값 일치 (전체)", lambda rs: _pass_rate(rs)),
        ("기대값 일치 (이어지는 질문: 3, 6, 9, 11, 14번)", lambda rs: _pass_rate([r for r in rs if r["seq"] in FOLLOW_UP_SEQS])),
        ("기대값 일치 (그 밖의 질문)", lambda rs: _pass_rate([r for r in rs if r["seq"] not in FOLLOW_UP_SEQS])),
        ("기대값 일치 (앞쪽 1~10번)", lambda rs: _pass_rate([r for r in rs if r["seq"] <= 10])),
        ("기대값 일치 (뒤쪽 11~20번)", lambda rs: _pass_rate([r for r in rs if r["seq"] > 10])),
        ("형식 오류가 난 횟수 (앞쪽 1~10번)", lambda rs: str(sum(r["format_errors"] for r in rs if r["seq"] <= 10))),
        ("형식 오류가 난 횟수 (뒤쪽 11~20번)", lambda rs: str(sum(r["format_errors"] for r in rs if r["seq"] > 10))),
        ("응답 시간 ms (평균 / 중앙값 / 최대)", _latency),
        ("응답 시간 ms, 뒤쪽 11~20번 (평균 / 중앙값 / 최대)", lambda rs: _latency([r for r in rs if r["seq"] > 10])),
    ]
    for label, fn in rows:
        lines.append(f"| {label} | {fn(by_mode['before'])} | {fn(by_mode['after'])} |")

    lines += ["", "## 질문별", "", "일치는 기대값과 맞은 횟수 / 답이 나온 횟수. 답 분포는 type/reply 와 나온 횟수.", ""]
    lines += ["| 게임 | seq | 입력 | 기대 | before 일치 | after 일치 | before 답 | after 답 |", "|---|---|---|---|---|---|---|---|"]
    questions: dict[tuple, dict[str, list[dict]]] = defaultdict(lambda: {mode: [] for mode in MODES})
    for record in records:
        questions[(record["game"], record["seq"])][record["mode"]].append(record)
    answers = {case["game"]: case["answer"] for cases in _load_games().values() for case in cases}
    for (game, seq), modes in sorted(questions.items()):
        first = (modes["before"] or modes["after"])[0]
        expect = " / ".join(str(v).replace("True", "true").replace("False", "false") for v in first["expect"].values())
        mark = " ★" if seq in FOLLOW_UP_SEQS else ""
        lines.append(
            f"| {answers.get(game, game)} | {seq}{mark} | {first['input']} | {expect} "
            f"| {_pass_count(modes['before'])} | {_pass_count(modes['after'])} "
            f"| {_distribution(modes['before'])} | {_distribution(modes['after'])} |"
        )
    lines += ["", "★ 앞 문답을 알아야 답할 수 있는 질문", ""]

    path = raw_file.with_suffix(".md")
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def _count(records: list[dict], status: str) -> int:
    return sum(1 for r in records if r["status"] == status)


def _rate(n: int, total: int) -> str:
    return f"{n} / {total} ({n / total:.1%})" if total else "-"


def _per(n: int, total: int) -> str:
    """횟수와, 질문 100개당 몇 번인지."""
    return f"{n} (질문 100개당 {n / total * 100:.1f}번)" if total else "-"


def _pass_rate(records: list[dict]) -> str:
    answered = [r for r in records if r["status"] == "ok"]
    return _rate(sum(1 for r in answered if r["passed"]), len(answered))


def _pass_count(records: list[dict]) -> str:
    answered = [r for r in records if r["status"] == "ok"]
    return f"{sum(1 for r in answered if r['passed'])} / {len(answered)}" if records else "-"


def _latency(records: list[dict]) -> str:
    values = [r["latency_ms"] for r in records if r["status"] == "ok"]
    if not values:
        return "-"
    return f"{statistics.mean(values):.0f} / {statistics.median(values):.0f} / {max(values)}"


def _distribution(records: list[dict]) -> str:
    counts = Counter(
        f"{r['data']['type']}/{r['data']['reply']}" if r["status"] == "ok" else {"error": "호출 실패", "format_error": "형식 오류"}[r["status"]]
        for r in records
    )
    return ", ".join(f"{key} {n}" for key, n in counts.most_common()) or "-"


if __name__ == "__main__":
    sys.exit(main())
