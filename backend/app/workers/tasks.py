# -*- coding: utf-8 -*-
"""Celery tasks. Currently lightweight placeholders for M2 batch processing."""
from __future__ import annotations

from app.workers.celery_app import celery_app


@celery_app.task(name="app.workers.tasks.ping")
def ping() -> str:
    return "pong"


@celery_app.task(name="app.workers.tasks.warm_index")
def warm_index() -> dict:
    """Placeholder for M2: pre-build a cross-drawing search cache."""
    return {"status": "noop", "detail": "in-memory index is rebuilt per search in v2.0"}
