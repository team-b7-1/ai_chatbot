from app.errors import AppError
from app.models.game import Game
from app.repositories.games import get_category_by_code, get_random_word, save_game

def start_game(session, user_id, category_code):
    """카테고리를 확인하고 게임을 저장한다."""
    category = get_category_by_code(session, category_code)     # 예 : "animal"
    # API 명세 4장 5번 : 없는 카테고리는 400 오류
    if category is None:
        raise AppError(400, "VALIDATION_ERROR", "선택할 수 없는 카테고리입니다.")
    word = get_random_word(session, category.id)    # 예 : 1번 카테고리의 단어
    if word is None:
        raise RuntimeError("선택한 카테고리에 사용할 수 있는 단어가 없습니다.")
    game = Game(
        user_id = user_id,
        category_id = category.id,
        word_id = word.id,
    )
    saved_game = save_game(session, game)    # 저장된 게임
    return saved_game, category