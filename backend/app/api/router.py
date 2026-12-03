# -*- coding: utf-8 -*-
"""Aggregate API router."""
from __future__ import annotations

from fastapi import APIRouter

from app.api import admin, auth, drawings, matches, system

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(drawings.router)
api_router.include_router(matches.router)
api_router.include_router(admin.router)
api_router.include_router(system.router)
