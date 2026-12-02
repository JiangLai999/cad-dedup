# -*- coding: utf-8 -*-
"""Per-view normalization: translate, PCA-rotate and scale to a canonical frame.

Normalized coordinates are scale-free, which is what makes uniform-scale
("等比例相似件") matching work: a copy scaled by k maps onto the same frame.
"""
from __future__ import annotations

import math

import numpy as np

from ..types import BBox, Circle, NormalizedView, Segment, View


def _sample_points(view: View, max_points: int = 5000) -> np.ndarray:
    """Sample the view geometry for PCA / scale estimation."""
    diag = max(view.diag, 1e-6)
    step = max(diag * 0.02, 0.5)
    points: list[tuple[float, float]] = []
    for seg in view.segments:
        n = max(2, min(64, int(math.ceil(seg.length / step)) + 1))
        xs = np.linspace(seg.x1, seg.x2, n)
        ys = np.linspace(seg.y1, seg.y2, n)
        points.extend(zip(xs.tolist(), ys.tolist()))
    for circ in view.circles:
        angles = np.linspace(0.0, 2.0 * math.pi, 32, endpoint=False)
        xs = circ.cx + circ.r * np.cos(angles)
        ys = circ.cy + circ.r * np.sin(angles)
        points.extend(zip(xs.tolist(), ys.tolist()))
    if not points:
        return np.zeros((0, 2), dtype=np.float64)
    arr = np.asarray(points, dtype=np.float64)
    if len(arr) > max_points:
        arr = arr[:: max(1, len(arr) // max_points)]
    return arr


def normalize_view(view: View) -> NormalizedView | None:
    """Return a normalized copy of the view, or None if it has no geometry."""
    if view.bbox is None:
        return None
    pts = _sample_points(view)
    if len(pts) < 3:
        return None
    cx, cy = view.bbox.center
    centered = pts - np.array([cx, cy], dtype=np.float64)

    # PCA: align the major axis with the X axis.  The eigenvector sign is
    # arbitrary, so the 180-degree ambiguity is resolved at match time.
    theta = 0.0
    if len(centered) >= 3:
        try:
            cov = np.cov(centered.T)
            eigvals, eigvecs = np.linalg.eigh(cov)
            major = eigvecs[:, int(np.argmax(eigvals))]
            theta = math.atan2(float(major[1]), float(major[0]))
        except Exception:  # noqa: BLE001 - degenerate geometry, keep theta=0
            theta = 0.0

    c, s = math.cos(-theta), math.sin(-theta)
    rot = np.array([[c, -s], [s, c]], dtype=np.float64)
    rotated = centered @ rot.T
    x0, y0 = rotated.min(axis=0)
    x1, y1 = rotated.max(axis=0)
    scale = float(np.hypot(x1 - x0, y1 - y0))
    if scale <= 1e-9:
        return None
    offset = np.array([(x0 + x1) / 2.0, (y0 + y1) / 2.0], dtype=np.float64)

    def transform_xy(x: float, y: float) -> tuple[float, float]:
        p = np.array([x - cx, y - cy], dtype=np.float64) @ rot.T
        p = (p - offset) / scale
        return float(p[0]), float(p[1])

    norm_segments: list[Segment] = []
    for seg in view.segments:
        x1n, y1n = transform_xy(seg.x1, seg.y1)
        x2n, y2n = transform_xy(seg.x2, seg.y2)
        norm_segments.append(Segment(x1n, y1n, x2n, y2n, seg.layer))

    norm_circles: list[Circle] = []
    for circ in view.circles:
        cxn, cyn = transform_xy(circ.cx, circ.cy)
        norm_circles.append(Circle(cxn, cyn, circ.r / scale, circ.layer))

    return NormalizedView(
        idx=view.idx,
        segments=norm_segments,
        circles=norm_circles,
        bbox_orig=view.bbox,
        theta_deg=math.degrees(theta),
        scale=scale,
        n_bend_lines=len(view.bend_segments),
    )


def normalized_bbox(norm: NormalizedView) -> BBox:
    xs: list[float] = []
    ys: list[float] = []
    for seg in norm.segments:
        xs.extend((seg.x1, seg.x2))
        ys.extend((seg.y1, seg.y2))
    for circ in norm.circles:
        xs.extend((circ.cx - circ.r, circ.cx + circ.r))
        ys.extend((circ.cy - circ.r, circ.cy + circ.r))
    if not xs:
        return BBox(-0.5, -0.5, 0.5, 0.5)
    return BBox(min(xs), min(ys), max(xs), max(ys))
