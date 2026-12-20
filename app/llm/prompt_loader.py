"""프롬프트 파일을 읽어 LLM에 보낼 문자열로 만든다.

프롬프트 원문은 app/llm/prompts/<이름>.txt 에 둔다. 설계는 docs/prompt-spec.md.
프롬프트를 고칠 때는 새 파일을 만들지 않고 이 파일을 고쳐서 커밋한다. 이전 내용은 git 이력에 남는다.
"""

from pathlib import Path

PROMPT_DIR = Path(__file__).parent / "prompts"


def load_prompt(name: str = "answer_turn") -> str:
    """프롬프트 원문을 그대로 읽는다. {answer} 같은 자리는 채우지 않는다."""
    return (PROMPT_DIR / f"{name}.txt").read_text(encoding="utf-8")


def render_system_prompt(
    answer: str,
    category: str,
    aliases: list[str],
) -> str:
    """시스템 프롬프트의 {answer}, {category}, {aliases} 자리를 채운다.

    프롬프트 안에 JSON 예시의 중괄호가 있어서 str.format()은 쓰지 않는다.
    """
    # 임시: 동의어가 없을 때의 표기는 미정이다 (docs/prompt-spec.md 7장).
    aliases_text = ", ".join(aliases) if aliases else "없음"
    return (
        load_prompt("answer_turn")
        .replace("{answer}", answer)
        .replace("{category}", category)
        .replace("{aliases}", aliases_text)
    )


def build_user_message(user_input: str, history: list[dict] | None = None) -> str:
    """이번 입력을 <user_input> 태그로 감싼다. history가 있으면 <history> 블록을 그 앞에 붙인다.

    history는 같은 게임의 이전 문답이다. 오래된 것부터: [{"question": "포유류야?", "answer": "YES"}, ...]
    question은 사용자가 입력한 글, answer는 그때 돌려준 답 코드(YES | NO | UNANSWERABLE)다. 정답 단어가 아니다.
    만들어지는 블록:
        <history>
        1. 포유류야? → YES
        </history>
    """
    message = "<user_input>\n" + user_input + "\n</user_input>"
    if not history:
        return message
    lines = [f"{i}. {turn['question']} → {turn['answer']}" for i, turn in enumerate(history, start=1)]
    return "<history>\n" + "\n".join(lines) + "\n</history>\n" + message
