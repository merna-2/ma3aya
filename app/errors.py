from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException


class ErrorDetail(BaseModel):
    code: str
    message: str
    # U-3: always an object ({} when empty) so every endpoint has the same shape;
    # request validation errors (422) put their field errors under details.fields.
    details: Any = Field(default_factory=dict)


class ErrorResponse(BaseModel):
    success: bool = False
    error: ErrorDetail


def errors(*codes):
    return {code: {"model": ErrorResponse} for code in codes}


class APIError(HTTPException):
    def __init__(self, status, code, message, details=None, headers=None):
        detail = ErrorDetail(code=code, message=message, details={} if details is None else details)
        super().__init__(status, detail, headers)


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
        fields = [
            {"location": error["loc"], "message": error["msg"]}
            for error in exc.errors()
        ]
        details = {"fields": fields}  # U-3: details is always an object, 422 included
        return JSONResponse(
            ErrorResponse(
                error=ErrorDetail(code="validation_error", message="Check the request fields.", details=details)
            ).model_dump(),
            status_code=422,
        )
