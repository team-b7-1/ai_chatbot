from sqlmodel import Session, select
from sqlalchemy import func
from app.models import Category, Word

# API 명세 4장 5번 : 선택한 카테고리 확인
def get_category_by_code(session: Session, code: str) -> Category | None:
    """카테고리 코드로 DB에서 해당 카테고리를 찾는다."""
    statement = select(Category).where(Category.code == code)   # 예 : "animal"
    return session.exec(statement).first()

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