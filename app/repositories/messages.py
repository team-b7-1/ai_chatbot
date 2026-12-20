from sqlmodel import Session, select

from app.models import GameMessage


def get_game_messages(session: Session, game_id: int):
    """게임에 속한 문답을 순서대로 조회한다."""
    statement = (
        select(GameMessage)
        .where(GameMessage.game_id == game_id)
        .order_by(GameMessage.seq)
    )
    return session.exec(statement).all()


# API 명세 4장 6번 : 같은 요청으로 저장된 문답 조회
def get_message_by_key(
        session: Session,
        game_id: int,
        idempotency_key: str,
) -> GameMessage | None:
    """같은 게임과 요청 키로 저장된 문답을 찾는다."""
    statement = select(GameMessage).where(
        GameMessage.game_id == game_id,
        GameMessage.idempotency_key == idempotency_key,
    )
    return session.exec(statement).first()
