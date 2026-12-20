import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class AppError(Exception):
    """API 명세 1장의 에러. 어디서든 raise AppError(...)를 하면 같은 모양으로 응답한다."""

    def __init__(self, status_code: int, code: str, message: str):
        self.status_code = status_code
        self.code = code
        self.message = message


def error_body(request: Request, code: str, message: str) -> dict:
        # request_id는 app/request_id.py 미들웨어가 요청마다 넣어 둔 값
    return {"code": code, "message": message, "request_id": getattr(request.state, "request_id", None)}


async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content=error_body(request, exc.code, exc.message))


async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    """FastAPI 기본 422 대신 400 VALIDATION_ERROR로 보낸다 (API 명세 1장)."""
    first = exc.errors()[0]
    field = first["loc"][-1] if first.get("loc") else "입력"
    return JSONResponse(
        status_code=400,
        content=error_body(request, "VALIDATION_ERROR", f"{field}: 입력 형식이 올바르지 않습니다."),
    )


logger = logging.getLogger(__name__)


async def catch_unexpected_errors(request: Request, call_next):
    """예상 못 한 예외도 500 INTERNAL_ERROR 공통 형식으로 보낸다 (API 명세 1장).

    exception_handler(Exception)로 등록하면 가장 바깥에서 처리돼 CORS 헤더가 빠지고,
    브라우저는 응답 대신 CORS 오류만 보게 된다. 그래서 CORS 안쪽의 미들웨어로 잡는다.
    """
    try:
        return await call_next(request)
    except Exception:
        logger.exception("처리하지 못한 예외: %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=500,
            content=error_body(request, "INTERNAL_ERROR", "서버에 문제가 생겼습니다. 잠시 후 다시 시도해 주세요."),
        )


def register_error_handlers(app: FastAPI) -> None:
    """main.py에서 CORS 미들웨어보다 먼저 불러야 500 응답에도 CORS 헤더가 붙는다."""
    app.add_exception_handler(AppError, app_error_handler)
    app.add_exception_handler(RequestValidationError, validation_error_handler)
    app.middleware("http")(catch_unexpected_errors)