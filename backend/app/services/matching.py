# -*- coding: utf-8 -*-
"""Search / matching service: run algorithm on persisted drawings and store results."""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    DRAWING_READY,
    JOB_DONE,
    MatchJob,
    MatchResult,
    Drawing,
    User,
)
from app.services.audit import log_audit
from app.services.fingerprints import build_drawing_features
from cad_dedup.match.engine import match_drawings


def _display_name(drawing: Drawing) -> str:
    return drawing.title or drawing.file_no or f"Drawing #{drawing.id}"


def run_search(
    db: Session,
    *,
    query: Drawing,
    top_n: int,
    actor: User | None = None,
    ip: str | None = None,
) -> tuple[MatchJob, list[MatchResult]]:
    if query.is_deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="查询图纸不存在")
    if query.status != DRAWING_READY or not query.views:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="查询图纸尚未完成解析，无法检索",
        )

    candidates = db.scalars(
        select(Drawing).where(
            Drawing.id != query.id,
            Drawing.is_deleted.is_(False),
            Drawing.status == DRAWING_READY,
        )
    ).all()

    job = MatchJob(
        query_drawing_id=query.id,
        status="running",
        created_by=actor.id if actor else None,
    )
    db.add(job)
    db.flush()

    query_features = build_drawing_features(_display_name(query), query.views)
    scored: list[tuple[float, Drawing, object]] = []
    for candidate in candidates:
        if not candidate.views:
            continue
        candidate_features = build_drawing_features(_display_name(candidate), candidate.views)
        result = match_drawings(query_features, candidate_features)
        scored.append((result.score, candidate, result))

    scored.sort(key=lambda item: item[0], reverse=True)
    rows: list[MatchResult] = []
    for score, candidate, result in scored[:top_n]:
        row = MatchResult(
            job_id=job.id,
            candidate_drawing_id=candidate.id,
            score=float(score),
            score_class=result.score_class,
            scale_k=result.scale_k,
            matched_views=result.matched_views,
            view_pairs=[
                {
                    "q_idx": pair.q_idx,
                    "c_idx": pair.c_idx,
                    "similarity": round(pair.similarity, 4),
                    "scale_ratio": round(pair.scale_ratio, 4),
                }
                for pair in result.view_pairs
            ],
            reason=result.reason,
        )
        db.add(row)
        rows.append(row)

    job.status = JOB_DONE
    job.finished_at = datetime.now(timezone.utc)
    log_audit(
        db,
        action="search.run",
        object_type="drawing",
        object_id=query.id,
        payload={"job_id": job.id, "top_n": top_n, "candidates": len(candidates)},
        actor_id=actor.id if actor else None,
        ip=ip,
    )
    db.commit()
    for row in rows:
        db.refresh(row)
    db.refresh(job)
    return job, rows


def match_display_names(db: Session, rows: list[MatchResult]) -> dict[int, str]:
    ids = {row.candidate_drawing_id for row in rows}
    if not ids:
        return {}
    drawings = db.scalars(select(Drawing).where(Drawing.id.in_(ids))).all()
    return {drawing.id: _display_name(drawing) for drawing in drawings}
