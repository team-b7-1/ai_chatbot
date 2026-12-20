"""요청마다 번호(request_id)를 붙이는 미들웨어 (API 명세 1장).

요청이 들어오면 번호를 하나 만들어 request.state.request_id에 넣는다.
- 에러 응답 본문의 request_id (app/errors.py)
- 게임 API의 서버 로그·AI 호출 로그 (app/routers/games.py)
가 모두 이 값을 쓴다. 응답 헤더 X-Request-ID에도 같은 값을 넣어서,
화면에서 오류가 나면 이 번호 하나로 서버 로그를 찾을 수 있다.
"""
from uuid import uuid4

from fastapi import FastAPI, Request

REQUEST_ID_HEADER = "X-Request-ID"


async def add_request_id(request: Request, call_next):
    """번호를 만들어 요청에 붙이고, 응답 헤더에도 같은 번호를 넣는다."""
    request_id = str(uuid4())
    request.state.request_id = request_id
    response = await call_next(request)
    response.headers[REQUEST_ID_HEADER] = request_id
    return response


def register_request_id(app: FastAPI) -> None:
    """main.py에서 register_error_handlers 다음, CORS 앞에 부른다.

    미들웨어는 나중에 등록한 것이 바깥에서 먼저 실행된다.
    그래서 이 순서면 500 INTERNAL_ERROR 응답에도 번호가 붙고, CORS 헤더도 그대로 붙는다.
    """
    app.middleware("http")(add_request_id)