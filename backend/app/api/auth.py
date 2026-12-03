# -*- coding: utf-8 -*-
"""Authentication endpoints (OAuth2 password flow + JWT refresh)."""
from __future__ import annotations

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.security import (
    REFRESH_TOKEN,
    create_access_token,
    create_refresh_token,
    decode_token,
    verify_password,
)
from app.deps import get_current_user
from app.models import User
from app.schemas import RefreshRequest, Token, UserRead
from app.services.audit import log_audit

router = APIRouter(prefix="/auth", tags=["auth"])


def _token_pair(user: User) -> Token:
    return Token(
        access_token=create_access_token(user.id, user.role),
        refresh_token=create_refresh_token(user.id, user.role),
    )


@router.post("/login", response_model=Token, summary="用户名密码登录")
def login(
    request: Request,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
) -> Token:
    user = db.scalar(select(User).where(User.username == form_data.username))
    if user is None or not user.is_active or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户名或密码错误",
            headers={"WWW-Authenticate": "Bearer"},
        )
    log_audit(
        db,
        action="auth.login",
        object_type="user",
        object_id=user.id,
        actor_id=user.id,
        ip=request.client.host if request.client else None,
    )
    db.commit()
    return _token_pair(user)


@router.post("/refresh", response_model=Token, summary="刷新访问令牌")
def refresh(payload: RefreshRequest, db: Session = Depends(get_db)) -> Token:
    credentials_exc = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="无效或过期的刷新令牌",
    )
    try:
        claims = decode_token(payload.refresh_token)
    except jwt.PyJWTError as exc:
        raise credentials_exc from exc
    if claims.get("type") != REFRESH_TOKEN:
        raise credentials_exc
    user = db.get(User, int(claims.get("sub", 0)))
    if user is None or not user.is_active:
        raise credentials_exc
    return _token_pair(user)


@router.get("/me", response_model=UserRead, summary="当前用户信息")
def me(current_user: User = Depends(get_current_user)) -> User:
    return current_user
