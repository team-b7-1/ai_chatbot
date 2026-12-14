from sqlmodel import Field, SQLModel, UniqueConstraint


class Category(SQLModel, table=True):
    """정답 카테고리: 동물, 음식 (API 명세 7장 categories)"""

    __tablename__ = "categories"

    id: int | None = Field(default=None, primary_key=True)
    code: str = Field(unique=True)  # "animal", "food"
    name: str                       # "동물", "음식"
    description: str


class Word(SQLModel, table=True):
    """정답 단어 (API 명세 7장 words)"""

    __tablename__ = "words"
    # 같은 카테고리에 같은 단어가 두 번 들어가지 않게 막는다
    __table_args__ = (UniqueConstraint("category_id", "word"),)

    id: int | None = Field(default=None, primary_key=True)
    category_id: int = Field(foreign_key="categories.id", index=True)
    word: str
    aliases: str = Field(default="[]")  # 동의어 목록을 JSON 문자열로 저장
    level: str                          # 쉬움 / 보통 / 어려움
    is_active: bool = Field(default=True)