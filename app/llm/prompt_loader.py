"""프롬프트 파일을 읽어 LLM에 보낼 문자열로 만든다.

프롬프트 원문은 app/llm/prompts/<이름>.<버전>.txt 에 둔다. 설계는 docs/prompt-spec.md.
"""

from pathlib import Path

PROMPT_DIR = Path(__file__).parent / "prompts"
DEFAULT_VERSION = "v1"


def load_prompt(name: str = "answer_turn", version: str = DEFAULT_VERSION) -> str:
    """프롬프트 원문을 그대로 읽는다. {answer} 같은 자리는 채우지 않는다."""
    return (PROMPT_DIR / f"{name}.{version}.txt").read_text(encoding="utf-8")


def render_system_prompt(
    answer: str,
    category: str,
    aliases: list[str],
    version: str = DEFAULT_VERSION,
) -> str:
    """시스템 프롬프트의 {answer}, {category}, {aliases} 자리를 채운다.

    프롬프트 안에 JSON 예시의 중괄호가 있어서 str.format()은 쓰지 않는다.
    """
    # 임시: 동의어가 없을 때의 표기는 미정이다 (docs/prompt-spec.md 7장).
    aliases_text = ", ".join(aliases) if aliases else "없음"
    return (
        load_prompt("answer_turn", version)
        .replace("{answer}", answer)
        .replace("{category}", category)
        .replace("{aliases}", aliases_text)
    )


def build_user_message(history: list[dict], user_input: str) -> str:
    """이전 문답과 이번 입력을 메시지 하나로 만든다.

    history는 answer_turn 계약과 같은 모양이다: [{"content": "...", "reply": "YES"}]
    임시: 이 형식은 미정이다 (docs/prompt-spec.md 7장).
    """
    if history:
        lines = [
            f'{i}. 입력: "{turn["content"]}" → 답: {turn["reply"]}'
            for i, turn in enumerate(history, start=1)
        ]
    else:
        lines = ["(없음)"]
    return (
        "[이전 기록]\n"
        + "\n".join(lines)
        + "\n\n<user_input>\n"
        + user_input
        + "\n</user_input>"
    )
