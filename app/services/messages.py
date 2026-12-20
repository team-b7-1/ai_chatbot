import json
from datetime import datetime, timezone

from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

from app.errors import AppError
from app.llm.answer_turn import answer_turn
from app.llm import call_log
from app.llm.clients import AIError, AITimeoutError
from app.models import Game, GameMessage
from app.repositories.categories import get_category_by_id
from app.repositories.games import get_user_game, reserve_game_turn
from app.repositories.messages import get_game_messages, get_message_by_key
from app.repositories.words import get_word_by_id


def load_message_history(session: Session, game_id: int) -> list[dict[str, str]]:
    """현재 게임의 이전 문답을 AI에 전달할 형식으로 구성한다."""
    messages = get_game_messages(session, game_id)
    return [
        {"question": message.content, "answer": message.reply}
        for message in messages
    ]


# API 명세 6장: AI에 전달할 게임 정답 정보 준비
def load_answer_context(session: Session, game: Game) -> tuple[str, str, list[str]]:
    """게임에 연결된 카테고리·정답·동의어를 준비한다."""
    category = get_category_by_id(session, game.category_id)
    word = get_word_by_id(session, game.word_id)
    if category is None or word is None:
        raise AppError(500, "INTERNAL_ERROR", "서버 데이터에 문제가 있습니다.")

    try:
        aliases = json.loads(word.aliases)
    except (TypeError, ValueError) as error:
        raise AppError(500, "INTERNAL_ERROR", "서버 데이터에 문제가 있습니다.") from error
    if not isinstance(aliases, list) or any(not isinstance(item, str) for item in aliases):
        raise AppError(500, "INTERNAL_ERROR", "서버 데이터에 문제가 있습니다.")

    return category.name, word.word, aliases


# API 명세 4장 6번 : 게임 진행 상태 확인
def ensure_game_in_progress(game: Game) -> None:
    """게임이 종료됐다면 질문을 받지 않도록 오류를 발생시킨다."""
    if game.status != "in_progress":
        raise AppError(409, "GAME_ENDED", "이미 끝난 게임입니다.")


# API 명세 4장 6번 : 질문을 보낼 수 있는 게임인지 확인
def get_playable_game(session: Session, game_id: int, user_id: int):
    """사용자의 게임을 찾고 진행 중인지 확인한다."""
    game = get_user_game(session, game_id, user_id)

    if game is None:
        raise AppError(404, "NOT_FOUND", "게임을 찾을 수 없습니다.")

    ensure_game_in_progress(game)
    return game


# API 명세 4장 6번 : 같은 요청으로 저장된 문답 확인
def find_existing_message(
        session: Session,
        game_id: int,
        idempotency_key: str | None,
):
    """요청 키가 있으면 같은 게임의 기존 문답을 찾는다."""
    if idempotency_key is None:
        return None
    return get_message_by_key(
        session,
        game_id = game_id,
        idempotency_key = idempotency_key,
    )


# API 명세 4장 6번 : 질문 처리 전 게임과 재요청 확인
def prepare_message_request(
        session: Session,
        game_id: int,
        user_id: int,
        idempotency_key: str | None,
):
    """본인 게임과 기존 요청을 확인하고 처리에 필요한 정보를 반환한다."""
    # 먼저 로그인한 사용자의 게임인지 확인한다.
    game = get_user_game(session, game_id, user_id)
    if game is None:
        raise AppError(404, "NOT_FOUND", "게임을 찾을 수 없습니다.")

    # 이미 처리한 요청이라면 게임이 종료됐어도 기존 문답을 반환한다.
    existing_message = find_existing_message(
        session,
        game_id = game_id,
        idempotency_key = idempotency_key,
    )
    if existing_message is not None:
        return game, existing_message

    # 새로운 요청일 때만 게임이 진행 중인지 확인한다.
    ensure_game_in_progress(game)
    return game, None


# API 명세 4장 6번: 문답과 현재 게임의 응답 구성
def build_message_response(
    game: Game,
    message: GameMessage,
    answer: str,
) -> dict:
    """저장된 문답과 현재 게임 정보를 응답 형태로 구성한다."""
    return {
        "message": {
            "seq": message.seq,  # 문답 순서
            "content": message.content,  # 사용자의 입력
            "kind": message.kind,  # 질문 또는 정답 시도
            "reply": message.reply,  # 답변 코드
            "created_at": message.created_at,  # 문답 저장 시각
        },
        "game": {
            "id": game.id,  # 게임 번호
            "status": game.status,  # 현재 게임 상태
            "used_count": game.used_count,  # 사용한 횟수
            "max_count": game.max_count,  # 최대 횟수
            "remaining_count": game.max_count - game.used_count,  # 남은 횟수
            "answer": None if game.status == "in_progress" else answer,
            "ended_at": game.ended_at,  # 게임 종료 시각
        },
    }


# API 명세 4장 6번: 재요청의 기존 문답과 현재 게임 응답
def build_existing_message_response(session: Session, game: Game, message: GameMessage) -> dict:
    """게임의 정답을 조회해 기존 문답과 현재 게임 응답을 구성한다."""
    word = get_word_by_id(session, game.word_id)
    if word is None:
        raise AppError(500, "INTERNAL_ERROR", "서버 데이터에 문제가 있습니다.")
    return build_message_response(game, message, word.word)


# API 명세 6장: AI 호출 및 오류 변환
def call_ai_for_message(
    *,
    category: str,
    answer: str,
    aliases: list[str],
    user_input: str,
    request_id: str,
    user_id: int,
    game_id: int,
    history: list[dict[str, str]],
) -> dict:
    """이번 입력과 이전 문답을 AI에 전달하고 호출 오류를 공통 오류로 바꾼다."""
    try:
        return answer_turn(
            category=category,
            answer=answer,
            aliases=aliases,
            user_input=user_input,
            request_id=request_id,
            user_id=user_id,
            game_id=game_id,
            history=history,
        )
    except AITimeoutError as error:
        raise AppError(504, "AI_TIMEOUT", "AI 응답 시간이 초과됐습니다.") from error
    except AIError as error:
        raise AppError(502, "AI_ERROR", "AI 응답을 처리하지 못했습니다.") from error


# API 명세 4장 6번: 경합 후 재요청 재확인
def replay_or_raise_ended(
    session: Session,
    game_id: int,
    user_id: int,
    idempotency_key: str | None,
    *,
    integrity_error: bool = False,
) -> dict:
    """저장된 재요청이 있으면 반환하고 없으면 상황에 맞는 오류를 낸다."""
    game = get_user_game(session, game_id, user_id)
    if game is None:
        raise AppError(404, "NOT_FOUND", "게임을 찾을 수 없습니다.")

    existing_message = find_existing_message(session, game_id, idempotency_key)
    if existing_message is not None:
        return build_existing_message_response(session, game, existing_message)

    if integrity_error:
        raise AppError(500, "INTERNAL_ERROR", "서버 데이터에 문제가 있습니다.")
    raise AppError(409, "GAME_ENDED", "이미 끝난 게임입니다.")


# API 명세 4장 6번: 새로운 질문·정답 시도 처리
def process_new_message(
    session: Session,
    game: Game,
    content: str,
    idempotency_key: str | None,
    request_id: str,
) -> dict:
    """AI 판단 후 문답과 게임 상태를 하나의 트랜잭션으로 저장한다."""
    game_id, user_id = game.id, game.user_id
    category, answer, aliases = load_answer_context(session, game)
    history = load_message_history(session, game_id)

    # AI 응답을 기다리는 동안 DB 트랜잭션을 열어 두지 않는다.
    session.rollback()
    try:
        result = call_ai_for_message(
            category=category,
            answer=answer,
            aliases=aliases,
            user_input=content,
            request_id=request_id,
            user_id=user_id,
            game_id=game_id,
            history=history,
        )
    except AppError as error:
        # AI 오류가 발생한 뒤 게임이 포기됐는지 다시 확인한다.
        if error.code in ("AI_ERROR", "AI_TIMEOUT"):
            session.rollback()
            current_game = get_user_game(session, game_id, user_id)
            if current_game is not None and current_game.status == "given_up":
                raise AppError(409, "GAME_ENDED", "이미 끝난 게임입니다.") from error
        raise

    try:
        seq = reserve_game_turn(session, game_id)
        if seq is None:
            session.rollback()
            return replay_or_raise_ended(session, game_id, user_id, idempotency_key)

        # 조건부 갱신된 최신 횟수를 읽는다.
        session.expire_all()
        current_game = session.get(Game, game_id)

        reply = result["reply"]
        if result["is_correct"]:
            reply = "CORRECT"
            current_game.status = "success"
            current_game.ended_at = datetime.now(timezone.utc)
        elif seq >= current_game.max_count:
            current_game.status = "failed"
            current_game.ended_at = datetime.now(timezone.utc)

        message = GameMessage(
            game_id=game_id,
            seq=seq,
            content=content,
            kind=result["intent"],
            reply=reply,
            idempotency_key=idempotency_key,
            request_id=request_id,
        )
        session.add_all([current_game, message])
        session.commit()

    except IntegrityError:
        # 변경을 취소하고 먼저 저장된 같은 요청이 있는지 확인한다.
        session.rollback()
        try:
            response = replay_or_raise_ended(
                session, game_id, user_id, idempotency_key, integrity_error=True
            )
        except AppError:
            # 기존 결과가 없으면 저장 실패를 기록한다.
            call_log.log_event(
                "db_save_fail", level="ERROR", request_id=request_id,
                user_id=user_id, game_id=game_id,
            )
            raise

        # 다른 요청이 먼저 저장한 경우 중복 요청으로 기록한다.
        call_log.log_event(
            "db_save_skipped", request_id=request_id,
            user_id=user_id, game_id=game_id, reason="duplicate_request",
        )
        return response
    except Exception:
        session.rollback()
        call_log.log_event("db_save_fail", level="ERROR", request_id=request_id,
                           user_id=user_id, game_id=game_id)
        raise

    # 저장이 확정된 경우에만 성공 로그를 기록한다.
    call_log.log_event("db_save_success", request_id=request_id,
                       user_id=user_id, game_id=game_id, seq=seq)
    session.refresh(current_game)
    session.refresh(message)
    return build_message_response(current_game, message, answer)
