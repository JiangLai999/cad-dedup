# -*- coding: utf-8 -*-
"""Pydantic request/response schemas."""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Token(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RefreshRequest(BaseModel):
    refresh_token: str


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    email: str | None = None
    full_name: str | None = None
    role: str
    is_active: bool
    created_at: datetime | None = None


class UserCreate(BaseModel):
    username: str = Field(min_length=2, max_length=64)
    password: str = Field(min_length=6, max_length=128)
    email: str | None = None
    full_name: str | None = None
    role: Literal["admin", "engineer", "reviewer", "viewer"] = "engineer"


class UserUpdate(BaseModel):
    email: str | None = None
    full_name: str | None = None
    role: Literal["admin", "engineer", "reviewer", "viewer"] | None = None
    is_active: bool | None = None
    password: str | None = Field(default=None, min_length=6, max_length=128)


class UserList(BaseModel):
    items: list[UserRead]
    total: int


class ViewFeatureRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    view_idx: int
    scale: float
    n_loops: int = 0
    n_circles: int = 0
    n_bend: int = 0


class DrawingRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    file_no: str | None = None
    title: str | None = None
    material: str | None = None
    thickness: float | None = None
    format: str
    sha256: str
    status: str
    parse_error: str | None = None
    n_views: int
    stats: dict | None = None
    uploader_id: int | None = None
    created_at: datetime | None = None
    views: list[ViewFeatureRead] = []


class DrawingList(BaseModel):
    items: list[DrawingRead]
    total: int
    limit: int
    offset: int


class SearchRequest(BaseModel):
    drawing_id: int
    top_n: int = Field(default=10, ge=1, le=50)


class MatchItem(BaseModel):
    id: int
    job_id: int
    query_drawing_id: int
    candidate_drawing_id: int
    candidate_name: str | None = None
    score: float
    score_class: str = Field(serialization_alias="class", validation_alias="score_class")
    scale_k: float | None = None
    matched_views: int = 0
    reason: str | None = None
    created_at: datetime | None = None


class MatchDetail(MatchItem):
    view_pairs: list[dict] = []
    report_url: str | None = None


class SearchResponse(BaseModel):
    job_id: int
    query_drawing_id: int
    status: str
    results: list[MatchItem]


class MatchList(BaseModel):
    items: list[MatchDetail]
    total: int
    limit: int
    offset: int


class ReviewRequest(BaseModel):
    decision: Literal["reused", "rework", "rejected"]
    reason: str | None = None


class FeedbackCreate(BaseModel):
    label: Literal["same", "similar", "different"]
    reason: str | None = None


class SettingsPayload(BaseModel):
    thresholds: dict = Field(default_factory=dict)
    weights: dict = Field(default_factory=dict)


class AuditRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    actor_id: int | None = None
    action: str
    object_type: str
    object_id: int | None = None
    payload: dict | None = None
    ip: str | None = None
    created_at: datetime | None = None


class AuditList(BaseModel):
    items: list[AuditRead]
    total: int
    limit: int
    offset: int


class Message(BaseModel):
    message: str


class HealthResponse(BaseModel):
    status: str
    version: str
    database: str = "ok"
