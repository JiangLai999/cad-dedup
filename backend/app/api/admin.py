# -*- coding: utf-8 -*-
"""Admin endpoints: user management, settings, audit log."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.security import hash_password
from app.deps import get_current_user, require_roles
from app.models import ROLE_ADMIN, ROLE_ENGINEER, ROLE_REVIEWER, ROLE_VIEWER, ROLES, AuditLog, User
from app.schemas import (
    AuditList,
    AuditRead,
    Message,
    SettingsPayload,
    UserCreate,
    UserList,
    UserRead,
    UserUpdate,
)
from app.services.audit import log_audit
from app.services.settings import get_settings_payload, update_settings_payload

router = APIRouter(tags=["admin"])


# ---------------------------------------------------------------------------
# users
# ---------------------------------------------------------------------------
@router.get("/users", response_model=UserList, summary="用户列表（admin）")
def list_users(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_ADMIN)),  # noqa: ARG001
) -> UserList:
    rows = db.scalars(select(User).order_by(User.id)).all()
    return UserList(items=[UserRead.model_validate(row) for row in rows], total=len(rows))


@router.post("/users", response_model=UserRead, status_code=status.HTTP_201_CREATED, summary="创建用户（admin）")
def create_user(
    payload: UserCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_ADMIN)),
) -> User:
    if payload.role not in ROLES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="非法角色")
    exists = db.scalar(select(User).where(User.username == payload.username))
    if exists is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="用户名已存在")
    user = User(
        username=payload.username,
        email=payload.email,
        full_name=payload.full_name,
        hashed_password=hash_password(payload.password),
        role=payload.role,
        is_active=True,
    )
    db.add(user)
    log_audit(
        db,
        action="user.create",
        object_type="user",
        payload={"username": payload.username, "role": payload.role},
        actor_id=current_user.id,
        ip=request.client.host if request.client else None,
    )
    db.commit()
    db.refresh(user)
    return user


@router.patch("/users/{user_id}", response_model=UserRead, summary="更新用户（admin）")
def update_user(
    user_id: int,
    payload: UserUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_ADMIN)),
) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="用户不存在")
    changes = payload.model_dump(exclude_unset=True)
    if "role" in changes and changes["role"] not in ROLES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="非法角色")
    if "password" in changes and changes["password"]:
        user.hashed_password = hash_password(changes.pop("password"))
    for key, value in changes.items():
        setattr(user, key, value)
    log_audit(
        db,
        action="user.update",
        object_type="user",
        object_id=user.id,
        payload={"fields": sorted(changes.keys())},
        actor_id=current_user.id,
        ip=request.client.host if request.client else None,
    )
    db.commit()
    db.refresh(user)
    return user


@router.delete("/users/{user_id}", response_model=Message, summary="停用用户（admin）")
def deactivate_user(
    user_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_ADMIN)),
) -> Message:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="用户不存在")
    if user.id == current_user.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="不能停用当前登录用户")
    user.is_active = False
    log_audit(
        db,
        action="user.deactivate",
        object_type="user",
        object_id=user.id,
        actor_id=current_user.id,
        ip=request.client.host if request.client else None,
    )
    db.commit()
    return Message(message="用户已停用")


# ---------------------------------------------------------------------------
# settings
# ---------------------------------------------------------------------------
@router.get("/settings", response_model=SettingsPayload, summary="读取阈值/权重配置")
def read_settings(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),  # noqa: ARG001
) -> SettingsPayload:
    return SettingsPayload(**get_settings_payload(db))


@router.put("/settings", response_model=SettingsPayload, summary="更新阈值/权重配置（admin）")
def write_settings(
    payload: SettingsPayload,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_ADMIN)),
) -> SettingsPayload:
    try:
        result = update_settings_payload(
            db,
            payload.model_dump(exclude_unset=True),
            actor=current_user,
            ip=request.client.host if request.client else None,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return SettingsPayload(**result)


# ---------------------------------------------------------------------------
# audit
# ---------------------------------------------------------------------------
@router.get("/audit", response_model=AuditList, summary="审计日志（admin）")
def list_audit(
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_ADMIN)),  # noqa: ARG001
) -> AuditList:
    total = db.scalar(select(func.count()).select_from(AuditLog)) or 0
    rows = db.scalars(
        select(AuditLog).order_by(AuditLog.id.desc()).limit(limit).offset(offset)
    ).all()
    return AuditList(
        items=[AuditRead.model_validate(row) for row in rows], total=total, limit=limit, offset=offset
    )
