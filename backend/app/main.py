# -*- coding: utf-8 -*-
"""FastAPI application entrypoint."""
from __future__ import annotations

import time
import uuid
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from app import __version__
from app.api.router import api_router
from app.core.config import get_settings
from app.core.db import create_all
from app.core.logging import configure_logging
from app.core.metrics import HTTP_LATENCY, HTTP_REQUESTS
from app.seed import seed_admin

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):  # noqa: ARG001
    configure_logging(settings.log_level)
    if settings.database_url.startswith("sqlite") or settings.app_env in ("development", "test"):
        create_all()
    seed_admin()
    yield


app = FastAPI(
    title=settings.app_name,
    version=__version__,
    description="企业级 CAD 图纸查重 / 相似零件复用平台 API",
    lifespan=lifespan,
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
    redoc_url=None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def observability_middleware(request: Request, call_next):
    request_id = request.headers.get("x-request-id") or uuid.uuid4().hex[:12]
    structlog.contextvars.bind_contextvars(request_id=request_id, path=request.url.path)
    start = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:  # noqa: BLE001 - log & re-raise
        structlog.get_logger("app.request").exception("unhandled error")
        raise
    elapsed = time.perf_counter() - start
    route = request.scope.get("route")
    path_label = getattr(route, "path", request.url.path)
    HTTP_REQUESTS.labels(request.method, path_label, str(response.status_code)).inc()
    HTTP_LATENCY.labels(request.method, path_label).observe(elapsed)
    response.headers["X-Request-ID"] = request_id
    structlog.get_logger("app.request").info(
        "request",
        method=request.method,
        path=request.url.path,
        status=response.status_code,
        duration_ms=round(elapsed * 1000, 2),
    )
    structlog.contextvars.clear_contextvars()
    return response


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):  # noqa: ARG001
    return JSONResponse(status_code=500, content={"detail": "服务器内部错误"})


app.include_router(api_router, prefix=settings.api_v1_prefix)


@app.get("/", include_in_schema=False)
def root():
    return {"name": settings.app_name, "version": __version__, "docs": "/api/docs"}


@app.get("/metrics", include_in_schema=False)
def prometheus_metrics() -> Response:
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)
