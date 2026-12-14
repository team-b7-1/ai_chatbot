from sqlmodel import Session, SQLModel, create_engine

from app.config import DATABASE_URL

# SQLite는 기본으로 한 스레드에서만 연결을 쓰게 막는다.
# FastAPI는 여러 스레드에서 요청을 처리하므로 이 제한을 끈다.
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(DATABASE_URL, connect_args=connect_args)


def create_db_and_tables():
    """모델로 정의한 테이블이 DB에 없으면 만든다."""
    SQLModel.metadata.create_all(engine)


def get_session():
    """API 하나가 처리되는 동안 쓸 DB 세션을 열고, 끝나면 닫는다."""
    with Session(engine) as session:
        yield session