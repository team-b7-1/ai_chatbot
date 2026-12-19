from pydantic import BaseModel, Field, field_validator

# API 명세 4장 6번 : 질문·정답 입력 요청
class GameMessageRequest(BaseModel):
    """사용자가 입력한 질문이나 정답 시도를 받는다."""

    content: str = Field(min_length = 1, max_length = 100)      # 예 : "동물이야?"

    @field_validator("content", mode = "before")
    @classmethod
    def trim_content(cls, value):
        """입력 문자열의 앞뒤 공백을 제거한다."""
        return value.strip() if isinstance(value, str) else value