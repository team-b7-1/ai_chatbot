from sqlmodel import Session

from app.models import Word


# API 명세 4장 6번 : 게임에 연결된 정답 단어 조회
def get_word_by_id(session: Session, word_id: int) -> Word | None:
    """단어 번호로 기존 게임의 정답 단어를 조회한다."""
    return session.get(Word, word_id)