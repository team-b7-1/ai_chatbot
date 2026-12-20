"""초기 데이터 넣기 (API 명세 7장 seed)

서버가 켜질 때 자동으로 실행된다 (app/main.py의 lifespan).
직접 실행도 할 수 있다: python -m app.seed
- 카테고리와 단어(app/data/words.json)를 DB에 넣는다.
- .env의 ADMIN_EMAIL, ADMIN_PASSWORD로 관리자 계정 1개를 만든다.
- 이미 있는 것은 건너뛴다. 여러 번 실행해도 중복되지 않는다.
"""
import json
from pathlib import Path

from sqlmodel import Session, select

from app.config import ADMIN_EMAIL, ADMIN_PASSWORD
from app.db import create_db_and_tables, engine
from app.models import Category, User, Word
from app.models.user import UserRole
from app.models.word import CategoryCode
from app.security import hash_password

WORDS_FILE = Path(__file__).parent / "data" / "words.json"

# words.json의 키(영문 code)별 한글 이름과 설명
CATEGORY_INFO = {
    CategoryCode.animal: {"name": "동물", "description": "살아 있는 생물을 맞혀보세요."},
    CategoryCode.food: {"name": "음식", "description": "먹을 수 있는 것을 맞혀보세요."},
}


def get_or_create_category(session: Session, code: CategoryCode) -> tuple[Category, bool]:
    """카테고리를 찾고, 없으면 만든다. (카테고리, 새로 만들었는지)를 돌려준다."""
    category = session.exec(select(Category).where(Category.code == code)).first()
    if category:
        return category, False

    info = CATEGORY_INFO[code]
    category = Category(code=code, name=info["name"], description=info["description"])
    session.add(category)
    session.flush()  # 저장 전에 id를 받아온다 (단어에 category_id를 넣어야 해서)
    return category, True


def seed_words(session: Session) -> None:
    data = json.loads(WORDS_FILE.read_text(encoding="utf-8"))

    for code_text, items in data.items():
        code = CategoryCode(code_text)  # words.json에 없는 코드가 있으면 여기서 멈춘다
        category, created = get_or_create_category(session, code)

        # 이 카테고리에 이미 있는 단어들
        existing = set(session.exec(select(Word.word).where(Word.category_id == category.id)).all())

        added = 0
        for item in items:
            if item["word"] in existing:
                continue
            session.add(
                Word(
                    category_id=category.id,
                    word=item["word"],
                    aliases=json.dumps(item["aliases"], ensure_ascii=False),
                    level=item["level"],
                )
            )
            added += 1

        status = "새로 만듦" if created else "이미 있음"
        print(f"[{category.name}] 카테고리 {status}, 단어 {added}개 추가 (전체 {len(items)}개)")


def seed_admin(session: Session) -> None:
    if not ADMIN_EMAIL or not ADMIN_PASSWORD:
        print("[관리자] .env에 ADMIN_EMAIL, ADMIN_PASSWORD가 없어 건너뜀")
        return

    email = ADMIN_EMAIL.strip().lower()
    if session.exec(select(User).where(User.email == email)).first():
        print(f"[관리자] {email} 이미 있음")
        return

    session.add(
        User(
            email=email,
            password_hash=hash_password(ADMIN_PASSWORD),
            nickname="관리자",
            role=UserRole.admin,
        )
    )
    print(f"[관리자] {email} 새로 만듦")


def run_seed() -> None:
    """카테고리·단어·관리자를 넣는다. 서버 시작(lifespan)과 직접 실행 둘 다 이 함수를 쓴다."""
    with Session(engine) as session:
        seed_words(session)
        seed_admin(session)
        session.commit()
    print("seed 완료")


if __name__ == "__main__":
    create_db_and_tables()
    run_seed()