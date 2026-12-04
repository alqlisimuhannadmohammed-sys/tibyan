"""FastAPI app factory — the one place that wires routers, the RFC 9457
exception handler, and OpenAPI metadata together (Analysis 3 §4.5.1 names
`public_app` as FastAPI explicitly; `doc/DECISIONS.md#D-ENG-B9-3`).
"""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from tibyan.public_api import routes_audits, routes_health, routes_lens, routes_meta
from tibyan.public_api.errors import ApiError, InternalError, NotFoundError, ValidationFailedError

PROBLEM_JSON = "application/problem+json"


def _problem_response(problem: dict[str, object], status: int) -> JSONResponse:
    return JSONResponse(status_code=status, content=problem, media_type=PROBLEM_JSON)


def create_app(dsn: str) -> FastAPI:
    app = FastAPI(
        title="Tibyan Public API",
        version="1.0.0",
        description=(
            "تبيان — REST العام (Analysis 3 §4.7). لا حقل score/grade/risk في أي استجابة (I6)."
        ),
    )
    app.state.dsn = dsn

    @app.exception_handler(ApiError)
    def _handle_api_error(request: Request, exc: ApiError) -> JSONResponse:
        problem = exc.to_problem(instance=str(request.url.path))
        return _problem_response(problem.model_dump(exclude_none=True), exc.status)

    @app.exception_handler(RequestValidationError)
    def _handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        # FastAPI's own body/query validation funnels into the SAME closed
        # code (`validation_failed`) as this router's own explicit checks —
        # one error shape for every 422, never a bare framework default.
        field_errors = [
            {"field": ".".join(str(p) for p in e["loc"]), "reason": e["msg"]} for e in exc.errors()
        ]
        converted = ValidationFailedError(errors=field_errors)
        problem = converted.to_problem(instance=str(request.url.path))
        return _problem_response(problem.model_dump(exclude_none=True), converted.status)

    @app.exception_handler(StarletteHTTPException)
    def _handle_http_exception(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        # Any route FastAPI itself 404s (no matching path at all) or a bare
        # `HTTPException` some future handler might still raise — same
        # problem+json envelope, never the framework's own plain-JSON default.
        converted: ApiError = NotFoundError() if exc.status_code == 404 else InternalError()
        problem = converted.to_problem(instance=str(request.url.path))
        return _problem_response(problem.model_dump(exclude_none=True), converted.status)

    @app.exception_handler(Exception)
    def _handle_unexpected(request: Request, _exc: Exception) -> JSONResponse:
        problem = InternalError().to_problem(instance=str(request.url.path))
        return _problem_response(problem.model_dump(exclude_none=True), 500)

    app.include_router(routes_health.router)
    app.include_router(routes_meta.router)
    app.include_router(routes_audits.router)
    app.include_router(routes_lens.router)
    return app


__all__ = ["create_app"]
