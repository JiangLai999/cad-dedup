# -*- coding: utf-8 -*-
"""Celery application (async tasks: batch import / report pre-generation)."""
from __future__ import annotations

from celery import Celery

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "cad_dedup",
    broker=settings.redis_url,
    backend=settings.redis_url,
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=60 * 30,
    worker_max_tasks_per_child=200,
)

celery_app.autodiscover_tasks(["app.workers"])

# Celery CLI (`celery -A app.workers.celery_app worker`) resolves an attribute
# named `app` or `celery` on the module; expose the conventional alias.
app = celery_app
