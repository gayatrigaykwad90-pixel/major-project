from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

import app.models  # ensure all declarative models are registered
from app.api.router import api_router
from app.config import settings, validate_jwt_secret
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
app.include_router(api_router, prefix=settings.api_prefix)


@app.exception_handler(HTTPException)
async def http_error_handler(_: Request, exc: HTTPException) -> JSONResponse:
    body = exc.detail if isinstance(exc.detail, dict) and {"detail", "error_code"} <= exc.detail.keys() else {
        "detail": str(exc.detail), "error_code": "HTTP_ERROR"
    }
    return JSONResponse(status_code=exc.status_code, content=body, headers=exc.headers)


@app.exception_handler(RequestValidationError)
async def validation_error_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse(status_code=422, content={
        "detail": "Request validation failed", "error_code": "VALIDATION_ERROR", "errors": jsonable_encoder(exc.errors())
    })


@app.get("/health", tags=["health"])
def health() -> dict[str, str]:
    return {"status": "ok"}
