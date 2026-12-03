# -*- coding: utf-8 -*-
"""System endpoints: health, readiness, Prometheus metrics."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.responses import Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app import __version__
from app.core.config import get_settings
from app.core.db import get_db
from app.schemas import HealthResponse

router = APIRouter(tags=["system"])
settings = get_settings()


@router.get("/healthz", response_model=HealthResponse, summary="存活检查")
def healthz() -> HealthResponse:
    return HealthResponse(status="ok", version=__version__)


@router.get("/readyz", response_model=HealthResponse, summary="就绪检查（含数据库）")
def readyz(db: Session = Depends(get_db)) -> HealthResponse:
    db.execute(text("SELECT 1"))
    return HealthResponse(status="ok", version=__version__, database="ok")


@router.get("/metrics", summary="Prometheus 指标")
def metrics() -> Response:
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)
