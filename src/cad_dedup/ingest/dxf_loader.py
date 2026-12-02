# -*- coding: utf-8 -*-
"""DXF -> geometry primitives (annotation stripped, units normalized to mm)."""
from __future__ import annotations

import collections
import math
from pathlib import Path

import ezdxf
from ezdxf import path as ezpath

from .. import config
from ..types import BBox, Circle, Segment

_LAYER_KIND_CACHE: dict[str, str] = {}


def classify_layer(name: str) -> str:
    """Map a DXF layer name to a semantic kind.

    Kinds: geometry, annotation, frame, center, hidden, bend.
    """
    key = (name or "0").strip().lower()
    if key in _LAYER_KIND_CACHE:
        return _LAYER_KIND_CACHE[key]
    kind = "geometry"
    if any(k in key for k in config.BEND_LAYER_KEYS):
        kind = "bend"
    elif any(k in key for k in config.FRAME_LAYER_KEYS):
        kind = "frame"
    elif any(k in key for k in config.ANNOTATION_LAYER_KEYS):
        kind = "annotation"
    elif any(k in key for k in config.CENTER_LAYER_KEYS):
        kind = "center"
    elif any(k in key for k in config.HIDDEN_LAYER_KEYS):
        kind = "hidden"
    _LAYER_KIND_CACHE[key] = kind
    return kind


def _iter_flat_entities(entities, depth: int = 0):
    """Yield modelspace entities with block INSERTs flattened (recursive)."""
    for entity in entities:
        if entity.dxftype() == "INSERT":
            if depth >= 8:
                continue
            try:
                children = list(entity.virtual_entities())
            except Exception:  # noqa: BLE001 - malformed block refs are skipped
                continue
            yield from _iter_flat_entities(children, depth + 1)
        else:
            yield entity


def _entity_layer(entity) -> str:
    try:
        return entity.dxf.layer or "0"
    except Exception:  # noqa: BLE001
        return "0"


def _path_to_segments(path, factor: float, layer: str) -> list[Segment]:
    segments: list[Segment] = []
    for sub in path.sub_paths():
        try:
            points = list(sub.flattening(max(0.1, 0.5)))
        except Exception:  # noqa: BLE001
            continue
        pts = [(v.x * factor, v.y * factor) for v in points]
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            if math.hypot(x2 - x1, y2 - y1) > 1e-6:
                segments.append(Segment(x1, y1, x2, y2, layer))
        if len(pts) > 2:
            (x1, y1), (x2, y2) = pts[0], pts[-1]
            if math.hypot(x2 - x1, y2 - y1) > 1e-6:
                segments.append(Segment(x2, y2, x1, y1, layer))
    return segments


def load_dxf(path: str | Path) -> dict:
    """Load a DXF file and return annotation-stripped geometry in millimetres.

    Returns a dict with keys:
        path, name, units (str), unit_to_mm (float),
        segments, circles, bend_segments, stats
    """
    path = Path(path)
    doc = ezdxf.readfile(str(path))
    units_code = int(getattr(doc, "units", 0) or 0)
    if not units_code:
        try:
            units_code = int(doc.header.get("$INSUNITS", 0) or 0)
        except Exception:  # noqa: BLE001
            units_code = 0
    factor = config.UNIT_TO_MM.get(units_code, 1.0)

    segments: list[Segment] = []
    circles: list[Circle] = []
    bend_segments: list[Segment] = []
    stats = {
        "units_code": units_code,
        "layers": collections.Counter(),
        "entity_types": collections.Counter(),
        "skipped_layers": collections.Counter(),
        "flatten_distance_mm": 0.5,
    }

    def process(entities) -> None:
        for entity in _iter_flat_entities(entities):
            etype = entity.dxftype()
            stats["entity_types"][etype] += 1
            layer = _entity_layer(entity)
            kind = classify_layer(layer)
            stats["layers"][f"{layer} [{kind}]"] += 1

            if etype in config.ANNOTATION_ENTITY_TYPES:
                stats["skipped_layers"][f"entity:{etype}"] += 1
                continue
            if kind in ("annotation", "frame", "center"):
                stats["skipped_layers"][layer] += 1
                continue
            if kind == "hidden":
                # Hidden lines are drawn inconsistently between drawings; ignore
                # by default so they do not distort view/outline matching.
                stats["skipped_layers"][layer] += 1
                continue
            if kind == "bend" and config.BEND_EXCLUDE_FROM_GEOMETRY:
                try:
                    bend_path = ezpath.make_path(entity)
                    bend_segments.extend(_path_to_segments(bend_path, factor, layer))
                except Exception:  # noqa: BLE001
                    pass
                stats["skipped_layers"][layer] += 1
                continue

            if etype == "CIRCLE":
                try:
                    c = entity.dxf.center
                    r = float(entity.dxf.radius) * factor
                    if r > 1e-6:
                        circles.append(Circle(c.x * factor, c.y * factor, r, layer))
                except Exception:  # noqa: BLE001
                    pass
                continue
            if etype == "POINT":
                continue
            try:
                p = ezpath.make_path(entity)
            except Exception:  # noqa: BLE001
                stats["skipped_layers"][f"unsupported:{etype}"] += 1
                continue
            segments.extend(_path_to_segments(p, factor, layer))

    process(doc.modelspace())
    # Some drawings keep geometry in a paper-space layout instead of modelspace.
    if len(segments) < 3 and len(circles) < 1:
        for layout in doc.layouts:
            if layout.name == "Model":
                continue
            process(layout)
            break

    # Remove degenerate duplicates that occasionally appear in exploded blocks.
    segments = _dedupe_segments(segments)
    stats["n_segments"] = len(segments)
    stats["n_circles"] = len(circles)
    stats["n_bend_segments"] = len(bend_segments)
    return {
        "path": str(path),
        "name": path.stem,
        "units": str(units_code),
        "unit_to_mm": factor,
        "segments": segments,
        "circles": circles,
        "bend_segments": bend_segments,
        "stats": stats,
    }


def _dedupe_segments(segments: list[Segment], quantize: float = 1e-3) -> list[Segment]:
    seen = set()
    unique: list[Segment] = []
    for s in segments:
        a = (round(s.x1 / quantize), round(s.y1 / quantize))
        b = (round(s.x2 / quantize), round(s.y2 / quantize))
        key = (a, b) if a <= b else (b, a)
        if key in seen:
            continue
        seen.add(key)
        unique.append(s)
    return unique


def geometry_bbox(segments: list[Segment], circles: list[Circle]) -> BBox | None:
    xs: list[float] = []
    ys: list[float] = []
    for s in segments:
        xs.extend((s.x1, s.x2))
        ys.extend((s.y1, s.y2))
    for c in circles:
        xs.extend((c.cx - c.r, c.cx + c.r))
        ys.extend((c.cy - c.r, c.cy + c.r))
    if not xs:
        return None
    return BBox(min(xs), min(ys), max(xs), max(ys))
