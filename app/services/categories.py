from sqlmodel import Session
from app.repositories.categories import get_categories

def list_categories(session: Session):
    """선택할 수 있는 카테고리 목록을 가져온다."""
    return get_categories(session)