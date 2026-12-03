# -*- coding: utf-8 -*-
"""Drawing import: validate, deduplicate, parse DXF, persist fingerprint rows."""
from __future__ import annotations

import hashlib
from pathlib import Path

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import DRAWING_READY, Drawing, User, ViewFingerprint
from app.services.audit import log_audit
from app.services.fingerprints import fingerprint_to_data, mask_to_png_b64
from app.services.storage import StorageBackend
from app.services.thumbnails import render_dxf_thumbnail
from cad_dedup.pipeline import process_dxf_full

settings = get_settings()


def _jsonable(value):
    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


def import_dxf(
    db: Session,
    storage: StorageBackend,
    *,
    data: bytes,
    filename: str,
    meta: dict | None = None,
    uploader: User | None = None,
    ip: str | None = None,
) -> tuple[Drawing, bool]:
    """Import a DXF file. Returns (drawing, created).

    Idempotent: identical sha256 returns the existing drawing (created=False).
    """
    meta = meta or {}
    suffix = Path(filename or "").suffix.lower()
    if suffix not in {f".{fmt}" for fmt in settings.supported_format_list}:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"仅支持 {', '.join(settings.supported_format_list)} 格式",
        )
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"文件超过 {settings.max_upload_mb}MB 限制",
        )
    if not data:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="空文件")

    sha = hashlib.sha256(data).hexdigest()
    existing = db.scalar(select(Drawing).where(Drawing.sha256 == sha, Drawing.is_deleted.is_(False)))
    if existing is not None:
        return existing, False

    # Parse before persisting the business row: reject invalid/complex drawings cleanly.
    tmp_dir = Path(settings.storage_local_root) / "_tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    tmp_path = tmp_dir / f"{sha}.dxf"
    tmp_path.write_bytes(data)
    try:
        features, norms = process_dxf_full(tmp_path)
    except Exception as exc:  # noqa: BLE001 - surface parser errors as 422
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"DXF 解析失败：{type(exc).__name__}: {exc}",
        ) from exc
    finally:
        tmp_path.unlink(missing_ok=True)

    if not features.views:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="未能从图纸中提取到有效几何视图（可能全部被标注/图层过滤）",
        )

    storage_key = f"drawings/{sha[:2]}/{sha}.dxf"
    storage.save_bytes(storage_key, data)

    drawing = Drawing(
        file_no=(meta.get("file_no") or None),
        title=(meta.get("title") or Path(filename).stem or None),
        material=(meta.get("material") or None),
        thickness=float(meta["thickness"]) if meta.get("thickness") not in (None, "") else None,
        format="dxf",
        storage_key=storage_key,
        sha256=sha,
        status=DRAWING_READY,
        n_views=len(features.views),
        stats=_jsonable(features.stats),
        uploader_id=uploader.id if uploader else None,
    )
    db.add(drawing)
    db.flush()

    for fp, norm in zip(features.views, norms):
        db.add(
            ViewFingerprint(
                drawing_id=drawing.id,
                view_idx=fp.view_idx,
                scale=fp.scale,
                data=fingerprint_to_data(fp, mask_to_png_b64(norm)),
            )
        )

    # Render thumbnail from the original bytes via a fresh temp file.
    thumb_tmp = tmp_dir / f"{sha}_thumb.dxf"
    thumb_tmp.write_bytes(data)
    try:
        thumbnail = render_dxf_thumbnail(thumb_tmp)
        storage.save_bytes(f"drawings/{drawing.id}/thumbnail.png", thumbnail)
    except Exception:  # noqa: BLE001 - thumbnail is best-effort
        pass
    finally:
        thumb_tmp.unlink(missing_ok=True)

    log_audit(
        db,
        action="drawing.import",
        object_type="drawing",
        object_id=drawing.id,
        payload={"filename": filename, "sha256": sha, "n_views": drawing.n_views},
        actor_id=uploader.id if uploader else None,
        ip=ip,
    )
    db.commit()
    db.refresh(drawing)
    return drawing, True


def import_dxf_file(
    db: Session,
    storage: StorageBackend,
    *,
    path: str | Path,
    meta: dict | None = None,
    uploader: User | None = None,
    ip: str | None = None,
) -> tuple[Drawing, bool]:
    path = Path(path)
    return import_dxf(
        db,
        storage,
        data=path.read_bytes(),
        filename=path.name,
        meta=meta,
        uploader=uploader,
        ip=ip,
    )
