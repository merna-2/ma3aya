from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException


class ErrorDetail(BaseModel):
    code: str
    message: str
    details: Any = None


class ErrorResponse(BaseModel):
    success: bool = False
    error: ErrorDetail


def errors(*codes):
    return {code: {"model": ErrorResponse} for code in codes}


class APIError(HTTPException):
    def __init__(self, status, code, message, details=None, headers=None):
        super().__init__(status, ErrorDetail(code=code, message=message, details=details), headers)


def install_handlers(app: FastAPI):
    @app.exception_handler(HTTPException)
    async def http_error(_request: Request, exc: HTTPException):
        detail = exc.detail
        if not isinstance(detail, ErrorDetail):
            detail = ErrorDetail(code=f"http_{exc.status_code}", message=str(detail))
        body = ErrorResponse(error=detail)
        return JSONResponse(body.model_dump(), status_code=exc.status_code, headers=exc.headers)

    @app.exception_handler(RequestValidationError)
    async def validation_error(_request: Request, exc: RequestValidationError):
        details = [
            {"location": error["loc"], "message": error["msg"]}
            for error in exc.errors()
        ]
        return JSONResponse(
            ErrorResponse(
                error=ErrorDetail(code="validation_error", message="Check the request fields.", details=details)
            ).model_dump(),
            status_code=422,
        )
