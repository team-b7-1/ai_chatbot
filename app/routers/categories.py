from fastapi import APIRouter, Depends
from sqlmodel import Session

from app.db import get_session
from app.deps import get_current_user
from app.models import User
from app.services.categories import list_categories

# API 명세 4장 4번 : 카테고리 목록 조회
router = APIRouter(prefix = "/api/categories", tags = ["게임"])

@router.get("")
def read_categories(
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    """로그인한 사용자에게 카테고리 목록을 반환한다."""
    categories = list_categories(session)

    # 예 : {"code": "animal", "name": "동물", "description": "..."}
    return [
        {
            "code": category.code,
            "name": category.name,
            "description": category.description,
        }
        for category in categories
    ]