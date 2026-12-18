from sqlmodel import Session, select
from sqlalchemy import func
from app.models import Word

def save_game(session, game):
    """전달받은 게임을 DB에 저장할 수 있도록 세션에 추가한다."""
    session.add(game)
    session.commit()
    session.refresh(game)
    return game

def get_random_word(session: Session, category_id: int) -> Word | None:
    """선택한 카테고리에서 사용 중인 단어 하나를 무작위로 찾는다."""
    statement = (
        select(Word)
        .where(Word.category_id == category_id, Word.is_active == True)
        .order_by(func.random())
    )
    return session.exec(statement).first()