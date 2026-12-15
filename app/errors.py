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
    # request_id는 다음 작업(미들웨어)에서 채운다. 그 전까지는 null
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


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AppError, app_error_handler)
    app.add_exception_handler(RequestValidationError, validation_error_handler)