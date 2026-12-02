# -*- coding: utf-8 -*-
"""Pairwise drawing similarity, scale estimation and A/B/C/D classification."""
from __future__ import annotations

import math

import numpy as np
from scipy.optimize import linear_sum_assignment

from .. import config
from ..types import DrawingFeatures, MatchResult, ViewFingerprint, ViewPair


def _cosine(a: np.ndarray, b: np.ndarray) -> float:
    na = float(np.linalg.norm(a))
    nb = float(np.linalg.norm(b))
    if na <= 1e-9 or nb <= 1e-9:
        return 0.0
    return float(np.clip(np.dot(a.ravel(), b.ravel()) / (na * nb), 0.0, 1.0))


def grid_similarity(q: ViewFingerprint, c: ViewFingerprint) -> float:
    """Max cosine over 90-degree rotations of the candidate (PCA sign ambiguity)."""
    best = 0.0
    grid_c = c.grid
    for k in range(4):
        rotated = np.rot90(grid_c, k)
        best = max(best, _cosine(q.grid, rotated))
    return best


def hu_similarity(q: ViewFingerprint, c: ViewFingerprint) -> float:
    diff = float(np.mean(np.abs(q.hu - c.hu)))
    return float(math.exp(-1.5 * diff))


def topology_similarity(q: ViewFingerprint, c: ViewFingerprint) -> float:
    loop_score = math.exp(-abs(q.n_loops - c.n_loops))
    hole_score = math.exp(-abs(q.n_circles - c.n_circles))
    bend_score = 1.0 - min(0.4, 0.1 * abs(q.n_bend - c.n_bend))

    area_score = 1.0
    qa = np.asarray(q.loop_areas[:6], dtype=np.float64)
    ca = np.asarray(c.loop_areas[:6], dtype=np.float64)
    if len(qa) and len(ca):
        n = min(len(qa), len(ca))
        area_score = 1.0 - float(np.mean(np.abs(qa[:n] - ca[:n])))
        area_score = max(0.0, area_score)
    elif len(qa) != len(ca):
        area_score = 0.0
    return 0.35 * loop_score + 0.25 * hole_score + 0.25 * area_score + 0.15 * bend_score


def hole_layout_similarity(q: ViewFingerprint, c: ViewFingerprint) -> float:
    nq, nc = len(q.hole_r), len(c.hole_r)
    if nq == 0 and nc == 0:
        return 1.0
    if nq == 0 or nc == 0:
        return 0.15
    count_score = 1.0 - abs(nq - nc) / max(nq, nc)
    qxy, cxy = q.hole_xy, c.hole_xy
    qr, cr = q.hole_r, c.hole_r
    scores = []
    for i in range(nq):
        d = np.linalg.norm(cxy - qxy[i], axis=1)
        j = int(np.argmin(d))
        dist = float(d[j])
        dist_score = math.exp(-dist / 0.06)
        r_score = math.exp(-abs(float(qr[i]) - float(cr[j])) / max(0.03, min(float(qr[i]), float(cr[j]))))
        scores.append(0.7 * dist_score + 0.3 * r_score)
    return float(count_score * (sum(scores) / len(scores)))


def view_similarity(q: ViewFingerprint, c: ViewFingerprint) -> dict:
    grid = grid_similarity(q, c)
    hu = hu_similarity(q, c)
    topo = topology_similarity(q, c)
    holes = hole_layout_similarity(q, c)
    w = config.VIEW_SIM_WEIGHTS
    total = w["grid"] * grid + w["hu"] * hu + w["topology"] * topo + w["holes"] * holes
    return {"grid": grid, "hu": hu, "topology": topo, "holes": holes, "total": float(total)}


def match_drawings(query: DrawingFeatures, candidate: DrawingFeatures) -> MatchResult:
    q_views, c_views = query.views, candidate.views
    if not q_views or not c_views:
        return MatchResult(query=query.name, candidate=candidate.name, score=0.0, score_class="D",
                           scale_k=None, scale_consistency=None, matched_views=0,
                           reason="缺少可比较的视图（几何为空或全部被过滤）")

    sim = np.zeros((len(q_views), len(c_views)), dtype=np.float64)
    weight = np.ones((len(q_views), len(c_views)), dtype=np.float64)
    for i, qv in enumerate(q_views):
        q_area = qv.bbox_orig.area if qv.bbox_orig is not None else qv.scale ** 2
        for j, cv in enumerate(c_views):
            sim[i, j] = view_similarity(qv, cv)["total"]
            c_area = cv.bbox_orig.area if cv.bbox_orig is not None else cv.scale ** 2
            weight[i, j] = math.sqrt(max(q_area, 1e-9) * max(c_area, 1e-9))

    # Match the most informative (largest) view pairs first.
    objective = sim * weight / max(float(weight.max()), 1e-9)
    row_idx, col_idx = linear_sum_assignment(-objective)
    pairs: list[ViewPair] = []
    for i, j in zip(row_idx, col_idx):
        s = float(sim[i, j])
        if s < config.MATCH_VIEW_MIN_SIM:
            continue
        # k is candidate size / query size: k>1 means the candidate part is larger.
        k = c_views[j].scale / q_views[i].scale if q_views[i].scale > 1e-9 else 1.0
        pairs.append(ViewPair(q_idx=int(i), c_idx=int(j), similarity=s, scale_ratio=float(k)))

    matched = len(pairs)
    if matched == 0:
        return MatchResult(query=query.name, candidate=candidate.name, score=0.0, score_class="D",
                           scale_k=None, scale_consistency=None, matched_views=0,
                           reason="没有视图能匹配上（形状差异过大）")

    wsum = 0.0
    wsim = 0.0
    for p in pairs:
        qv, cv = q_views[p.q_idx], c_views[p.c_idx]
        w = float(weight[p.q_idx, p.c_idx])
        wsum += w
        wsim += w * p.similarity
    mean_sim = wsim / wsum if wsum > 0 else 0.0
    max_sim = float(sim.max())
    coverage = min(1.0, 2.0 * matched / (len(q_views) + len(c_views)))
    wts = config.DRAWING_SIM_WEIGHTS
    score = wts["mean"] * mean_sim + wts["max"] * max_sim + wts["coverage"] * coverage

    ks = [p.scale_ratio for p in pairs if p.similarity >= config.SCALE_VIEW_MIN_SIM]
    scale_k: float | None = None
    scale_dev: float | None = None
    # Only estimate/report k when the shapes are similar enough for the scale
    # ratio to be meaningful (A/B classification candidates).
    if ks and score >= config.CLASS_A_MIN_SCORE:
        scale_k = float(np.median(ks))
        scale_dev = float(np.median(np.abs(np.asarray(ks) - scale_k)) / max(scale_k, 1e-9))

    score_class, reason = _classify(score, scale_k, scale_dev, matched, len(q_views), len(c_views))
    return MatchResult(
        query=query.name,
        candidate=candidate.name,
        score=float(score),
        score_class=score_class,
        scale_k=scale_k,
        scale_consistency=scale_dev,
        matched_views=matched,
        view_pairs=sorted(pairs, key=lambda p: p.q_idx),
        reason=reason,
    )


def _classify(score: float, k: float | None, dev: float | None, matched: int,
              n_q: int, n_c: int) -> tuple[str, str]:
    views_note = f"{matched} 对视图匹配（查询 {n_q} / 候选 {n_c}）"
    if score < config.CLASS_C_MIN_SCORE:
        return "D", f"相似度 {score:.3f} 过低，判为不同件；{views_note}"

    if score >= config.CLASS_A_MIN_SCORE:
        if k is None:
            return "A", f"相似度 {score:.3f}，形状一致（尺度信息不足，建议人工确认尺寸）；{views_note}"
        dev_txt = f"，比例一致性偏差 {dev:.1%}" if dev is not None else ""
        if abs(k - 1.0) <= config.SCALE_UNITY_TOL:
            return "A", f"相似度 {score:.3f}，形状一致且尺寸基本一致（候选/查询 k≈{k:.3f}{dev_txt}），可按同件直接复用（人工确认）"
        if dev is not None and dev <= config.CLASS_B_MAX_SCALE_DEV:
            inv = 1.0 / k if k > 1e-9 else 1.0
            return "B", (f"相似度 {score:.3f}，形状一致、候选图为查询图的 {k:.3f} 倍（{dev_txt.lstrip('，')}），"
                         f"建议按 {inv:.3f} 缩放候选图改图复用；需复核板厚/孔径/折弯半径等标准要素")
        return "C", f"相似度 {score:.3f}，各视图比例不一致（k≈{k:.3f}{dev_txt}），判为相似件（需改图）"

    # CLASS_C_MIN_SCORE <= score < CLASS_A_MIN_SCORE
    k_txt = f"，估计候选/查询 k≈{k:.3f}" if k is not None else ""
    return "C", f"相似度 {score:.3f}，存在差异{k_txt}，判为相似件（需改图复用）；{views_note}"


def search(query: DrawingFeatures, index: dict[str, DrawingFeatures], top_n: int = 10,
           exclude_self: bool = True) -> list[MatchResult]:
    results: list[MatchResult] = []
    q_key = str(query.path)
    for key, candidate in index.items():
        if exclude_self and (str(candidate.path) == q_key or candidate.name == query.name):
            continue
        results.append(match_drawings(query, candidate))
    results.sort(key=lambda r: r.score, reverse=True)
    return results[:top_n]
