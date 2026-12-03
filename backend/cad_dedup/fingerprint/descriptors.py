# -*- coding: utf-8 -*-
"""View fingerprints: raster occupancy grid, Hu moments, topology, holes."""
from __future__ import annotations

import math

import numpy as np
from PIL import Image, ImageDraw

from .. import config
from ..geometry.normalize import normalized_bbox
from ..types import NormalizedView, ViewFingerprint


def rasterize(norm: NormalizedView, size: int = config.MASK_SIZE, margin_px: int = 4) -> np.ndarray:
    """Render normalized geometry into a binary mask (uint8, 0/1)."""
    img = Image.new("L", (size, size), 0)
    draw = ImageDraw.Draw(img)
    bbox = normalized_bbox(norm)
    w = max(bbox.width, 1e-6)
    h = max(bbox.height, 1e-6)
    scale = min((size - 2 * margin_px) / w, (size - 2 * margin_px) / h)
    ox = (size - w * scale) / 2.0 - bbox.x0 * scale
    oy = (size - h * scale) / 2.0 - bbox.y0 * scale

    def to_px(x: float, y: float) -> tuple[float, float]:
        return (x * scale + ox, y * scale + oy)

    lw = config.MASK_LINE_WIDTH
    for seg in norm.segments:
        draw.line([to_px(seg.x1, seg.y1), to_px(seg.x2, seg.y2)], fill=255, width=lw)
    for circ in norm.circles:
        cx, cy = to_px(circ.cx, circ.cy)
        r = max(1.0, circ.r * scale)
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=255, width=lw)
    arr = np.asarray(img, dtype=np.uint8)
    return (arr > 127).astype(np.float32)


def occupancy_grid(mask: np.ndarray, grid: int = config.GRID_SIZE) -> np.ndarray:
    size = mask.shape[0]
    block = size // grid
    trimmed = mask[: block * grid, : block * grid]
    cells = trimmed.reshape(grid, block, grid, block).mean(axis=(1, 3)).astype(np.float32)
    norm = float(np.linalg.norm(cells))
    if norm > 1e-9:
        cells /= norm
    return cells


def hu_moments(mask: np.ndarray) -> np.ndarray:
    """7 log-scaled Hu moment invariants of a binary mask."""
    ys, xs = np.nonzero(mask)
    if len(xs) < 10:
        return np.zeros(7, dtype=np.float32)
    x = xs.astype(np.float64)
    y = ys.astype(np.float64)
    m00 = float(len(x))
    mx = x.mean()
    my = y.mean()
    xc = x - mx
    yc = y - my

    def mu(p: int, q: int) -> float:
        return float(np.sum((xc ** p) * (yc ** q)))

    mu00 = m00
    mu11 = mu(1, 1)
    mu20 = mu(2, 0)
    mu02 = mu(0, 2)
    mu30 = mu(3, 0)
    mu03 = mu(0, 3)
    mu21 = mu(2, 1)
    mu12 = mu(1, 2)

    def eta(p: int, q: int, val: float) -> float:
        denom = mu00 ** (1.0 + (p + q) / 2.0)
        return val / denom if denom > 1e-12 else 0.0

    n20 = eta(2, 0, mu20)
    n02 = eta(0, 2, mu02)
    n11 = eta(1, 1, mu11)
    n30 = eta(3, 0, mu30)
    n03 = eta(0, 3, mu03)
    n21 = eta(2, 1, mu21)
    n12 = eta(1, 2, mu12)

    hu = [
        n20 + n02,
        (n20 - n02) ** 2 + 4.0 * n11 ** 2,
        (n30 - 3.0 * n12) ** 2 + (3.0 * n21 - n03) ** 2,
        (n30 + n12) ** 2 + (n21 + n03) ** 2,
        (n30 - 3.0 * n12) * (n30 + n12) * ((n30 + n12) ** 2 - 3.0 * (n21 + n03) ** 2)
        + (3.0 * n21 - n03) * (n21 + n03) * (3.0 * (n30 + n12) ** 2 - (n21 + n03) ** 2),
        (n20 - n02) * ((n30 + n12) ** 2 - (n21 + n03) ** 2)
        + 4.0 * n11 * (n30 + n12) * (n21 + n03),
        (3.0 * n21 - n03) * (n30 + n12) * ((n30 + n12) ** 2 - 3.0 * (n21 + n03) ** 2)
        - (n30 - 3.0 * n12) * (n21 + n03) * (3.0 * (n30 + n12) ** 2 - (n21 + n03) ** 2),
    ]
    out = []
    for value in hu:
        out.append(math.copysign(1.0, value) * math.log10(1.0 + abs(value)))
    return np.asarray(out, dtype=np.float32)


def topology_signature(norm: NormalizedView, bbox_area: float) -> tuple[int, list[float]]:
    """Count closed loops and their normalized areas (via shapely polygonize)."""
    try:
        from shapely.geometry import LineString
        from shapely.ops import polygonize, unary_union

        lines = [LineString([(s.x1, s.y1), (s.x2, s.y2)]) for s in norm.segments]
        if not lines:
            return 0, []
        try:
            polys = list(polygonize(unary_union(lines)))
        except Exception:  # noqa: BLE001
            polys = list(polygonize(lines))
        areas = sorted(
            [p.area for p in polys if p.area > 1e-5 and bbox_area > 0],
            reverse=True,
        )
        return len(areas), [float(a / bbox_area) for a in areas]
    except Exception:  # noqa: BLE001 - shapely unavailable/invalid geometry
        return 0, []


def fingerprint_view(norm: NormalizedView) -> ViewFingerprint:
    mask = rasterize(norm)
    grid = occupancy_grid(mask)
    hu = hu_moments(mask)
    bbox = normalized_bbox(norm)
    bbox_area = max(bbox.area, 1e-9)
    n_loops, loop_areas = topology_signature(norm, bbox_area)

    holes = norm.circles
    hole_xy = np.asarray([[c.cx, c.cy] for c in holes], dtype=np.float32).reshape(-1, 2)
    hole_r = np.asarray([c.r for c in holes], dtype=np.float32)
    fill = float(mask.mean())

    return ViewFingerprint(
        view_idx=norm.idx,
        grid=grid,
        hu=hu,
        fill_ratio=fill,
        aspect=float(bbox.width / bbox.height) if bbox.height > 1e-9 else 1.0,
        n_loops=n_loops,
        n_circles=len(holes),
        n_bend=norm.n_bend_lines,
        loop_areas=loop_areas,
        hole_xy=hole_xy,
        hole_r=hole_r,
        scale=norm.scale,
        bbox_orig=norm.bbox_orig,
        mask_ok=bool(mask.sum() > 0),
    )
