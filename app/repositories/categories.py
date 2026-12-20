from sqlmodel import Session, select
from app.models import Category

# API 명세 4장 4번 : 카테고리 목록 조회
def get_categories(session: Session):
    """DB에 저장된 카테고리 목록을 조회한다."""
    statement = select(Category)
    return session.exec(statement).all()

# API 명세 4장 5번 : 선택한 카테고리 확인
def get_category_by_code(session: Session, code: str) -> Category | None:
    """카테고리 코드로 DB에서 해당 카테고리를 찾는다."""
    statement = select(Category).where(Category.code == code)   # 예 : "animal"
    return session.exec(statement).first()


# API 명세 6장: 게임의 카테고리 조회
def get_category_by_id(session: Session, category_id: int) -> Category | None:
    """카테고리 번호로 카테고리를 조회한다."""
    return session.get(Category, category_id)
