# -*- coding: utf-8 -*-
"""Simple DXF thumbnail renderer (whole drawing, annotation stripped)."""
from __future__ import annotations

import io
import math
from pathlib import Path

from PIL import Image, ImageDraw

from cad_dedup.ingest.dxf_loader import load_dxf


def render_dxf_thumbnail(path: str | Path, size: int = 512, margin: int = 12) -> bytes:
    data = load_dxf(path)
    segments = data["segments"]
    circles = data["circles"]

    xs: list[float] = []
    ys: list[float] = []
    for seg in segments:
        xs.extend((seg.x1, seg.x2))
        ys.extend((seg.y1, seg.y2))
    for circ in circles:
        xs.extend((circ.cx - circ.r, circ.cx + circ.r))
        ys.extend((circ.cy - circ.r, circ.cy + circ.r))

    image = Image.new("RGB", (size, size), "white")
    draw = ImageDraw.Draw(image)
    if not xs:
        return _to_png(image)

    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    span = max(x1 - x0, y1 - y0, 1e-6)
    scale = (size - 2 * margin) / span
    off_x = (size - (x1 - x0) * scale) / 2 - x0 * scale
    off_y = (size - (y1 - y0) * scale) / 2 - y0 * scale

    def to_px(x: float, y: float) -> tuple[float, float]:
        return (x * scale + off_x, y * scale + off_y)

    for seg in segments:
        draw.line([to_px(seg.x1, seg.y1), to_px(seg.x2, seg.y2)], fill=(35, 35, 35), width=2)
    for circ in circles:
        cx, cy = to_px(circ.cx, circ.cy)
        r = max(1.0, circ.r * scale)
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(35, 35, 35), width=2)
    return _to_png(image)


def _to_png(image: Image.Image) -> bytes:
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    return buf.getvalue()
