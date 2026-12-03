# -*- coding: utf-8 -*-
"""Seed the initial admin account from environment variables."""
from __future__ import annotations

import structlog
from sqlalchemy import func, select

from app.core.config import get_settings
from app.core.db import SessionLocal
from app.core.security import hash_password
from app.models import ROLE_ADMIN, User

logger = structlog.get_logger("app.seed")


def seed_admin() -> None:
    settings = get_settings()
    if not settings.seed_admin:
        return
    with SessionLocal() as db:
        try:
            count = db.scalar(select(func.count()).select_from(User)) or 0
            if count > 0:
                return
            admin = User(
                username=settings.admin_username,
                email=settings.admin_email,
                full_name="Administrator",
                hashed_password=hash_password(settings.admin_password),
                role=ROLE_ADMIN,
                is_active=True,
            )
            db.add(admin)
            db.commit()
            logger.info("seeded admin user", username=settings.admin_username)
        except Exception as exc:  # noqa: BLE001 - startup must not crash on seed issues
            db.rollback()
            logger.warning("admin seed skipped", error=str(exc))
