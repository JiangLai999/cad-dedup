# -*- coding: utf-8 -*-
"""Serialization bridge between ORM fingerprint rows and the algorithm dataclasses."""
from __future__ import annotations

import base64
import io

import numpy as np
from PIL import Image

from cad_dedup.types import BBox, DrawingFeatures, ViewFingerprint
from cad_dedup.geometry.normalize import NormalizedView  # noqa: F401  (typing/report reuse)
from cad_dedup.fingerprint.descriptors import rasterize


def mask_to_png_b64(norm: NormalizedView) -> str:
    mask = rasterize(norm)
    image = Image.fromarray((mask * 255).astype("uint8"), mode="L")
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("ascii")


def mask_from_b64(png_b64: str) -> np.ndarray:
    raw = base64.b64decode(png_b64)
    image = Image.open(io.BytesIO(raw)).convert("L")
    arr = np.asarray(image, dtype=np.uint8)
    return (arr > 127).astype(np.float32)


def bbox_to_dict(bbox: BBox | None) -> dict | None:
    if bbox is None:
        return None
    return {"x0": bbox.x0, "y0": bbox.y0, "x1": bbox.x1, "y1": bbox.y1}


def bbox_from_dict(data: dict | None) -> BBox | None:
    if not data:
        return None
    return BBox(data["x0"], data["y0"], data["x1"], data["y1"])


def fingerprint_to_data(fp: ViewFingerprint, mask_png_b64: str | None) -> dict:
    return {
        "grid": fp.grid.tolist(),
        "hu": fp.hu.tolist(),
        "fill_ratio": float(fp.fill_ratio),
        "aspect": float(fp.aspect),
        "n_loops": int(fp.n_loops),
        "n_circles": int(fp.n_circles),
        "n_bend": int(fp.n_bend),
        "loop_areas": [float(a) for a in fp.loop_areas],
        "hole_xy": fp.hole_xy.tolist(),
        "hole_r": fp.hole_r.tolist(),
        "bbox_orig": bbox_to_dict(fp.bbox_orig),
        "mask_png": mask_png_b64,
    }


def data_to_fingerprint(view_idx: int, data: dict, scale: float) -> ViewFingerprint:
    return ViewFingerprint(
        view_idx=view_idx,
        grid=np.asarray(data.get("grid", np.zeros((16, 16))), dtype=np.float32),
        hu=np.asarray(data.get("hu", np.zeros(7)), dtype=np.float32),
        fill_ratio=float(data.get("fill_ratio", 0.0)),
        aspect=float(data.get("aspect", 1.0)),
        n_loops=int(data.get("n_loops", 0)),
        n_circles=int(data.get("n_circles", 0)),
        n_bend=int(data.get("n_bend", 0)),
        loop_areas=[float(a) for a in data.get("loop_areas", [])],
        hole_xy=np.asarray(data.get("hole_xy", []), dtype=np.float32).reshape(-1, 2),
        hole_r=np.asarray(data.get("hole_r", []), dtype=np.float32),
        scale=float(scale),
        bbox_orig=bbox_from_dict(data.get("bbox_orig")),
    )


def build_drawing_features(name: str, rows) -> DrawingFeatures:
    """Build algorithm DrawingFeatures from ORM ViewFingerprint rows."""
    views = [data_to_fingerprint(row.view_idx, row.data or {}, row.scale) for row in rows]
    views.sort(key=lambda fp: fp.view_idx)
    return DrawingFeatures(
        path=name, name=name, units="mm", unit_to_mm=1.0, views=views, stats={}
    )
