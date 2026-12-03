# -*- coding: utf-8 -*-
"""Search, match results, diff report and review endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import HTMLResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.deps import get_current_user, get_storage, require_roles
from app.models import (
    FEEDBACK_LABELS,
    ROLE_ADMIN,
    ROLE_ENGINEER,
    ROLE_REVIEWER,
    Drawing,
    Feedback,
    MatchJob,
    MatchResult,
    User,
)
from app.schemas import (
    FeedbackCreate,
    MatchDetail,
    MatchItem,
    MatchList,
    Message,
    ReviewRequest,
    SearchRequest,
    SearchResponse,
)
from app.services.audit import log_audit
from app.services.matching import match_display_names, run_search
from app.services.report import generate_report
from app.services.storage import StorageBackend

router = APIRouter(tags=["matching"])

REVIEW_LABELS = {"reused": "same", "rework": "similar", "rejected": "different"}


def _to_item(row: MatchResult, query_drawing_id: int, candidate_name: str | None) -> MatchItem:
    return MatchItem(
        id=row.id,
        job_id=row.job_id,
        query_drawing_id=query_drawing_id,
        candidate_drawing_id=row.candidate_drawing_id,
        candidate_name=candidate_name,
        score=row.score,
        score_class=row.score_class,
        scale_k=row.scale_k,
        matched_views=row.matched_views,
        reason=row.reason,
        created_at=row.created_at,
    )


def _to_detail(row: MatchResult, query_drawing_id: int, candidate_name: str | None) -> MatchDetail:
    item = _to_item(row, query_drawing_id, candidate_name)
    return MatchDetail(
        **item.model_dump(),
        view_pairs=row.view_pairs or [],
        report_url=f"/api/v1/matches/{row.id}/report",
    )


@router.post("/search", response_model=SearchResponse, summary="以一张图纸检索相似/同件图纸")
def search_drawings(
    request: Request,
    payload: SearchRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> SearchResponse:
    query = db.get(Drawing, payload.drawing_id)
    if query is None or query.is_deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="查询图纸不存在")
    job, rows = run_search(
        db,
        query=query,
        top_n=payload.top_n,
        actor=current_user,
        ip=request.client.host if request.client else None,
    )
    names = match_display_names(db, rows)
    return SearchResponse(
        job_id=job.id,
        query_drawing_id=query.id,
        status=job.status,
        results=[_to_item(row, query.id, names.get(row.candidate_drawing_id)) for row in rows],
    )


@router.get("/matches", response_model=MatchList, summary="历史比对记录")
def list_matches(
    drawing_id: int | None = Query(default=None, description="按查询图纸过滤"),
    limit: int = Query(default=20, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),  # noqa: ARG001
) -> MatchList:
    stmt = select(MatchResult).join(MatchJob, MatchResult.job_id == MatchJob.id)
    count_stmt = select(func.count()).select_from(MatchResult).join(
        MatchJob, MatchResult.job_id == MatchJob.id
    )
    if drawing_id is not None:
        stmt = stmt.where(MatchJob.query_drawing_id == drawing_id)
        count_stmt = count_stmt.where(MatchJob.query_drawing_id == drawing_id)
    total = db.scalar(count_stmt) or 0
    rows = db.scalars(stmt.order_by(MatchResult.id.desc()).limit(limit).offset(offset)).all()
    job_ids = {row.job_id for row in rows}
    jobs = {
        job.id: job
        for job in db.scalars(select(MatchJob).where(MatchJob.id.in_(job_ids))).all()
    } if job_ids else {}
    names = match_display_names(db, rows)
    return MatchList(
        items=[
            _to_detail(row, jobs[row.job_id].query_drawing_id if row.job_id in jobs else 0,
                       names.get(row.candidate_drawing_id))
            for row in rows
        ],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/matches/{match_id}", response_model=MatchDetail, summary="比对详情")
def get_match(
    match_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),  # noqa: ARG001
) -> MatchDetail:
    row = db.get(MatchResult, match_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="比对记录不存在")
    job = db.get(MatchJob, row.job_id)
    names = match_display_names(db, [row])
    return _to_detail(
        row,
        job.query_drawing_id if job else 0,
        names.get(row.candidate_drawing_id),
    )


@router.get("/matches/{match_id}/report", response_class=HTMLResponse, summary="HTML 差异报告")
def get_match_report(
    match_id: int,
    db: Session = Depends(get_db),
    storage: StorageBackend = Depends(get_storage),
    current_user: User = Depends(get_current_user),  # noqa: ARG001
) -> HTMLResponse:
    row = db.get(MatchResult, match_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="比对记录不存在")
    html = generate_report(db, storage, row)
    return HTMLResponse(content=html)


@router.post("/matches/{match_id}/review", response_model=Message, summary="提交人工复核")
def review_match(
    match_id: int,
    payload: ReviewRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_ENGINEER, ROLE_REVIEWER)),
) -> Message:
    row = db.get(MatchResult, match_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="比对记录不存在")
    label = REVIEW_LABELS[payload.decision]
    if label not in FEEDBACK_LABELS:  # pragma: no cover - defensive
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="非法复核结论")
    db.add(
        Feedback(
            match_result_id=row.id,
            label=label,
            reason=payload.reason,
            user_id=current_user.id,
        )
    )
    log_audit(
        db,
        action="match.review",
        object_type="match_result",
        object_id=row.id,
        payload={"decision": payload.decision, "label": label, "reason": payload.reason},
        actor_id=current_user.id,
        ip=request.client.host if request.client else None,
    )
    db.commit()
    return Message(message="复核已记录")


@router.post("/matches/{match_id}/feedback", response_model=Message, summary="提交标注反馈")
def submit_feedback(
    match_id: int,
    payload: FeedbackCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Message:
    row = db.get(MatchResult, match_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="比对记录不存在")
    db.add(
        Feedback(
            match_result_id=row.id,
            label=payload.label,
            reason=payload.reason,
            user_id=current_user.id,
        )
    )
    log_audit(
        db,
        action="match.feedback",
        object_type="match_result",
        object_id=row.id,
        payload={"label": payload.label},
        actor_id=current_user.id,
        ip=request.client.host if request.client else None,
    )
    db.commit()
    return Message(message="反馈已记录")
