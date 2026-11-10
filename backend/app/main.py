from collections.abc import Mapping
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

import app.models  # ensure all declarative models are registered
from app.api.router import api_router
from app.config import settings, validate_jwt_secret
from app.core.http_security import install_http_security_middleware
from app.core.logging import configure_logging
from app.database import Base, SessionLocal, engine
from app.graph.graph_builder import initialize_schema, sync_reference_graph

configure_logging()
def initialize_application() -> None:
    if settings.database_url.startswith("sqlite"):
        Base.metadata.create_all(bind=engine)
    if initialize_schema():
        with SessionLocal() as db:
            sync_reference_graph(db)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    validate_jwt_secret()
    await run_in_threadpool(initialize_application)
    yield


app = FastAPI(title=settings.app_name, version="0.1.0", lifespan=lifespan)
# Deny-by-default CORS (empty allowlist unless CORS_ALLOWED_ORIGINS is set) +
# baseline security headers on every response, preflights included.
install_http_security_middleware(app)
app.include_router(api_router, prefix=settings.api_prefix)

_SECRET_FIELD_NAMES = frozenset({
    "token", "access_token", "refresh_token", "password", "secret", "api_key", "authorization",
})


def _sensitive_values(value, key=None) -> set[str]:
    """Collect submitted values under credential-like keys for message redaction."""
    values: set[str] = set()
    if isinstance(value, Mapping):
        for child_key, child in value.items():
            values.update(_sensitive_values(child, str(child_key).lower()))
    elif isinstance(value, (list, tuple)):
        for child in value:
            values.update(_sensitive_values(child, key))
    elif key in _SECRET_FIELD_NAMES and value is not None:
        values.add(str(value))
    return {item for item in values if item}


def _public_validation_errors(exc: RequestValidationError) -> list[dict]:
    """Return useful validation details without echoing inputs or exception context."""
    raw_errors = exc.errors()
    secrets = _sensitive_values(getattr(exc, "body", None))
    for error in raw_errors:
        location = error.get("loc", ())
        if any(str(part).lower() in _SECRET_FIELD_NAMES for part in location):
            input_value = error.get("input")
            if input_value is not None:
                secrets.add(str(input_value))

    public_errors = []
    for error in raw_errors:
        location = list(error.get("loc", ()))
        message = str(error.get("msg", "Invalid request"))
        for secret in sorted(secrets, key=len, reverse=True):
            message = message.replace(secret, "[redacted]")
            location = ["[redacted]" if item == secret else item for item in location]
        public_errors.append({
            "type": str(error.get("type", "value_error")),
            "loc": location,
            "msg": message,
        })
    return public_errors


@app.exception_handler(HTTPException)
async def http_error_handler(_: Request, exc: HTTPException) -> JSONResponse:
    body = exc.detail if isinstance(exc.detail, dict) and {"detail", "error_code"} <= exc.detail.keys() else {
        "detail": str(exc.detail), "error_code": "HTTP_ERROR"
    }
    return JSONResponse(status_code=exc.status_code, content=body, headers=exc.headers)


@app.exception_handler(RequestValidationError)
async def validation_error_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse(status_code=422, content={
        "detail": "Request validation failed",
        "error_code": "VALIDATION_ERROR",
        # In particular, omit Pydantic's `input`, `ctx`, and documentation URL:
        # inputs can contain passwords or bearer-style verification tokens.
        "errors": jsonable_encoder(_public_validation_errors(exc)),
    })


@app.get("/health", tags=["health"])
def health() -> dict[str, str]:
    return {"status": "ok"}
