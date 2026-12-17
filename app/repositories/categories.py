from sqlmodel import Session, select
from app.models import Category

# API 명세 4장 4번 : 카테고리 목록 조회
def get_categories(session: Session):
    """DB에 저장된 카테고리 목록을 조회한다."""
    statement = select(Category)
    return session.exec(statement).all()