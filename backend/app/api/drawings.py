# -*- coding: utf-8 -*-
"""Drawing library endpoints: upload, list, detail, delete, thumbnail."""
from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, Response, UploadFile, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.deps import get_current_user, get_storage, require_roles
from app.models import ROLE_ADMIN, ROLE_ENGINEER, Drawing, User
from app.schemas import DrawingList, DrawingRead, Message, ViewFeatureRead
from app.services.audit import log_audit
from app.services.importing import import_dxf
from app.services.storage import StorageBackend

router = APIRouter(prefix="/drawings", tags=["drawings"])


def _drawing_to_read(drawing: Drawing) -> DrawingRead:
    payload = DrawingRead.model_validate(drawing)
    payload.views = [
        ViewFeatureRead(
            view_idx=view.view_idx,
            scale=view.scale,
            n_loops=int((view.data or {}).get("n_loops", 0)),
            n_circles=int((view.data or {}).get("n_circles", 0)),
            n_bend=int((view.data or {}).get("n_bend", 0)),
        )
        for view in drawing.views
    ]
    return payload


@router.get("", response_model=DrawingList, summary="图纸列表")
def list_drawings(
    q: str | None = Query(default=None, description="按图号/标题/材料模糊搜索"),
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=20, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),  # noqa: ARG001 - auth only
) -> DrawingList:
    conditions = [Drawing.is_deleted.is_(False)]
    if q:
        like = f"%{q}%"
        conditions.append(
            or_(Drawing.file_no.ilike(like), Drawing.title.ilike(like), Drawing.material.ilike(like))
        )
    if status_filter:
        conditions.append(Drawing.status == status_filter)
    total = db.scalar(select(func.count()).select_from(Drawing).where(*conditions)) or 0
    rows = db.scalars(
        select(Drawing)
        .where(*conditions)
        .order_by(Drawing.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return DrawingList(
        items=[_drawing_to_read(row) for row in rows], total=total, limit=limit, offset=offset
    )


@router.post(
    "",
    response_model=DrawingRead,
    status_code=status.HTTP_201_CREATED,
    summary="上传 DXF 图纸并解析入库",
)
async def upload_drawing(
    request: Request,
    response: Response,
    file: UploadFile = File(...),
    file_no: str | None = Form(default=None),
    title: str | None = Form(default=None),
    material: str | None = Form(default=None),
    thickness: str | None = Form(default=None),
    db: Session = Depends(get_db),
    storage: StorageBackend = Depends(get_storage),
    current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_ENGINEER)),
) -> DrawingRead:
    data = await file.read()
    drawing, created = import_dxf(
        db,
        storage,
        data=data,
        filename=file.filename or "upload.dxf",
        meta={
            "file_no": file_no,
            "title": title,
            "material": material,
            "thickness": thickness,
        },
        uploader=current_user,
        ip=request.client.host if request.client else None,
    )
    if not created:
        response.status_code = status.HTTP_200_OK
    return _drawing_to_read(drawing)


@router.get("/{drawing_id}", response_model=DrawingRead, summary="图纸详情")
def get_drawing(
    drawing_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),  # noqa: ARG001
) -> DrawingRead:
    drawing = db.get(Drawing, drawing_id)
    if drawing is None or drawing.is_deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="图纸不存在")
    return _drawing_to_read(drawing)


@router.delete("/{drawing_id}", response_model=Message, summary="软删除图纸")
def delete_drawing(
    drawing_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_ENGINEER)),
) -> Message:
    drawing = db.get(Drawing, drawing_id)
    if drawing is None or drawing.is_deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="图纸不存在")
    drawing.is_deleted = True
    log_audit(
        db,
        action="drawing.delete",
        object_type="drawing",
        object_id=drawing.id,
        actor_id=current_user.id,
        ip=request.client.host if request.client else None,
    )
    db.commit()
    return Message(message="已删除")


@router.get("/{drawing_id}/thumbnail", summary="图纸缩略图")
def get_thumbnail(
    drawing_id: int,
    db: Session = Depends(get_db),
    storage: StorageBackend = Depends(get_storage),
    current_user: User = Depends(get_current_user),  # noqa: ARG001
) -> Response:
    drawing = db.get(Drawing, drawing_id)
    if drawing is None or drawing.is_deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="图纸不存在")
    key = f"drawings/{drawing.id}/thumbnail.png"
    if not storage.exists(key):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="缩略图不存在")
    return Response(content=storage.read_bytes(key), media_type="image/png")
