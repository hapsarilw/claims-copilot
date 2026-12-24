"""One error type for every broken rule, and one JSON shape for every error."""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from .schemas import ErrorOut


class RuleError(Exception):
    def __init__(self, status: int, code: str, message: str, fields: list[str] | None = None):
        super().__init__(message)
        self.status = status
        self.body = ErrorOut(code=code, message=message, fields=fields or [])


def add_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(RuleError)
    def broken_rule(request: Request, error: RuleError) -> JSONResponse:
        return JSONResponse(status_code=error.status, content=error.body.model_dump())

    @app.exception_handler(RequestValidationError)
    def bad_request(request: Request, error: RequestValidationError) -> JSONResponse:
        names = [str(item["loc"][-1]) for item in error.errors()]
        body = ErrorOut(code="invalid_request", message="The request has a missing or wrong value.", fields=names)
        return JSONResponse(status_code=422, content=body.model_dump())
