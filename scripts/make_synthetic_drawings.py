# -*- coding: utf-8 -*-
"""Generate synthetic multi-view mechanical drawings with labelled variants.

The synthetic set is deliberately small but covers the four interesting cases
from the requirement:

    A  same-size / annotation differs / view set differs / small notch added
    B  uniformly scaled (proportional) variants, k = 0.8 / 1.1 / 1.25
    C  (not generated explicitly; will emerge for strongly edited parts)
    D  a genuinely different part

All drawings are created with ezdxf and use standard layer names so the same
pipeline used for real DXF files applies.

Usage:
    .venv/Scripts/python.exe scripts/make_synthetic_drawings.py
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import ezdxf

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "data" / "synthetic"

SHEET_W, SHEET_H = 420.0, 297.0

# View placement (center coordinates on the sheet)
VIEW_OFFSETS = {
    "front": (100.0, 205.0),
    "top": (100.0, 100.0),
    "side": (290.0, 205.0),
}

# ---------------------------------------------------------------------------
# Part definitions in local view coordinates (millimetres, scale = 1)
# ---------------------------------------------------------------------------
PART_A = {
    "outline": [
        (-60, -30), (60, -30), (60, 30), (15, 30), (15, 25),
        (-15, 25), (-15, 30), (-60, 30),
    ],
    "holes": [(-35, 0, 5.0), (35, 0, 5.0)],
    "slot": [(-12, -17), (12, -17), (12, -7), (-12, -7)],
    "front_bends": [(0, -30, 0, 30)],
    "top_outline": [(-60, -20), (60, -20), (60, 20), (-60, 20)],
    "top_bends": [(-60, -12, 60, -12), (-60, 12, 60, 12)],
    "side_outline": [(-20, -10), (20, -10), (20, 10), (-20, 10)],
    "side_bends": [(0, -10, 0, 10)],
}

PART_A_NOTCH = {
    # A with an extra 20 x 4 notch on the bottom edge (a "bend/缺口" difference)
    "outline": [
        (-60, -30), (-10, -30), (-10, -26), (10, -26), (10, -30),
        (60, -30), (60, 30), (15, 30), (15, 25), (-15, 25),
        (-15, 30), (-60, 30),
    ],
    "holes": [(-35, 0, 5.0), (35, 0, 5.0)],
    "slot": [(-12, -17), (12, -17), (12, -7), (-12, -7)],
    "front_bends": [(0, -30, 0, 30)],
    "top_outline": [(-60, -20), (60, -20), (60, 20), (-60, 20)],
    "top_bends": [(-60, -12, 60, -12), (-60, 12, 60, 12)],
    "side_outline": [(-20, -10), (20, -10), (20, 10), (-20, 10)],
    "side_bends": [(0, -10, 0, 10)],
}

PART_B = {
    # Deliberately different part: L-shaped bracket, 4 holes, no slot.
    "outline": [
        (-80, -25), (80, -25), (80, 25), (-20, 25), (-20, -5), (-80, -5),
    ],
    "holes": [(-60, -15, 4.0), (-25, -15, 4.0), (20, -15, 4.0), (60, -15, 4.0)],
    "slot": [],
    "front_bends": [(-80, -5, 80, -5)],
    "top_outline": [(-80, -15), (80, -15), (80, 15), (-80, 15)],
    "top_bends": [(-80, -8, 80, -8)],
    "side_outline": [(-25, -15), (25, -15), (25, 15), (-25, 15)],
    "side_bends": [(0, -15, 0, 15)],
}

ANNOTATIONS = {
    "v1": {
        "width_text": "120",
        "height_text": "60",
        "hole_text": "2x\u00d810 THRU",
        "tol_text": "TOLERANCE UNLESS NOTED \u00b10.2",
        "title": "BRACKET A",
        "material": "STEEL Q235",
        "scale_text": "1:1",
    },
    "v2": {
        "width_text": "120 \u00b10.5",
        "height_text": "60 \u00b10.3",
        "hole_text": "2x\u00d810 H7",
        "tol_text": "TOLERANCE UNLESS NOTED \u00b10.05",
        "title": "BRACKET A (REV B)",
        "material": "STEEL Q345",
        "scale_text": "1:1",
    },
}

LAYERS = {
    "OUTLINE": 7,
    "HOLES": 4,
    "BEND": 3,
    "DIM": 1,
    "TEXT": 2,
    "TITLE_BLOCK": 8,
    "CENTER": 6,
}


def _new_doc() -> ezdxf.document.Drawing:
    doc = ezdxf.new("R2010", setup=False)
    doc.units = 4  # millimetres
    for name, color in LAYERS.items():
        if name not in doc.layers:
            doc.layers.add(name, color=color)
    return doc


def _pt(offset: tuple[float, float], scale: float, x: float, y: float) -> tuple[float, float]:
    return (offset[0] + scale * x, offset[1] + scale * y)


def _add_polyline(msp, points, layer: str) -> None:
    msp.add_lwpolyline(points, close=True, dxfattribs={"layer": layer})


def _add_line(msp, p1, p2, layer: str) -> None:
    msp.add_line(p1, p2, dxfattribs={"layer": layer})


def _add_text(msp, text: str, x: float, y: float, layer: str = "TEXT", height: float = 2.5) -> None:
    entity = msp.add_text(text, height=height, dxfattribs={"layer": layer})
    entity.set_placement((x, y))


def _add_linear_dim_h(msp, x0: float, x1: float, y: float, text: str, text_y_off: float = 2.0) -> None:
    _add_line(msp, (x0, y), (x1, y), "DIM")
    for x in (x0, x1):
        _add_line(msp, (x, y - 2.0), (x, y + 2.0), "DIM")
    _add_text(msp, text, (x0 + x1) / 2.0 - 3.0, y + text_y_off)


def _add_linear_dim_v(msp, y0: float, y1: float, x: float, text: str) -> None:
    _add_line(msp, (x, y0), (x, y1), "DIM")
    for y in (y0, y1):
        _add_line(msp, (x - 2.0, y), (x + 2.0, y), "DIM")
    _add_text(msp, text, x + 2.0, (y0 + y1) / 2.0 - 1.0)


def _add_center_mark(msp, cx: float, cy: float, r: float) -> None:
    d = r * 1.4
    _add_line(msp, (cx - d, cy), (cx + d, cy), "CENTER")
    _add_line(msp, (cx, cy - d), (cx, cy + d), "CENTER")


def _add_view_label(msp, text: str, cx: float, y: float) -> None:
    _add_text(msp, text, cx - 12.0, y, "TEXT", 3.0)


def _draw_front(msp, part: dict, offset, scale: float, ann: dict) -> None:
    outline = [_pt(offset, scale, x, y) for x, y in part["outline"]]
    _add_polyline(msp, outline, "OUTLINE")
    if part["slot"]:
        slot = [_pt(offset, scale, x, y) for x, y in part["slot"]]
        _add_polyline(msp, slot, "OUTLINE")
    for x, y, r in part["holes"]:
        cx, cy = _pt(offset, scale, x, y)
        msp.add_circle((cx, cy), radius=r * scale, dxfattribs={"layer": "HOLES"})
        _add_center_mark(msp, cx, cy, r * scale)
    for x1, y1, x2, y2 in part["front_bends"]:
        _add_line(msp, _pt(offset, scale, x1, y1), _pt(offset, scale, x2, y2), "BEND")

    # dimension + notes (annotation layer, must not influence geometry match)
    cx, cy = offset
    half_w = 60.0 * scale
    _add_linear_dim_h(msp, cx - half_w, cx + half_w, cy + 42 * scale, ann["width_text"])
    _add_linear_dim_v(msp, cy - 30 * scale, cy + 30 * scale, cx + 72 * scale, ann["height_text"])
    _add_text(msp, ann["hole_text"], cx - 22 * scale, cy + 33 * scale)
    _add_center_mark(msp, cx - 35 * scale, cy, 5 * scale)
    _add_view_label(msp, "FRONT VIEW", cx, cy - 45 * scale)
    _add_text(msp, ann["tol_text"], 30, 30)


def _draw_top(msp, part: dict, offset, scale: float) -> None:
    outline = [_pt(offset, scale, x, y) for x, y in part["top_outline"]]
    _add_polyline(msp, outline, "OUTLINE")
    for x, y, r in part["holes"]:
        cx, cy = _pt(offset, scale, x, 0)
        msp.add_circle((cx, cy), radius=r * scale, dxfattribs={"layer": "HOLES"})
    for x1, y1, x2, y2 in part["top_bends"]:
        _add_line(msp, _pt(offset, scale, x1, y1), _pt(offset, scale, x2, y2), "BEND")
    _add_view_label(msp, "TOP VIEW", offset[0], offset[1] - 30 * scale)


def _draw_side(msp, part: dict, offset, scale: float) -> None:
    outline = [_pt(offset, scale, x, y) for x, y in part["side_outline"]]
    _add_polyline(msp, outline, "OUTLINE")
    for x1, y1, x2, y2 in part["side_bends"]:
        _add_line(msp, _pt(offset, scale, x1, y1), _pt(offset, scale, x2, y2), "BEND")
    _add_view_label(msp, "SIDE VIEW", offset[0], offset[1] - 18 * scale)


def _draw_title_block(msp, ann: dict) -> None:
    x0, y0, x1, y1 = 240.0, 8.0, 412.0, 80.0
    msp.add_lwpolyline(
        [(x0, y0), (x1, y0), (x1, y1), (x0, y1)],
        close=True,
        dxfattribs={"layer": "TITLE_BLOCK"},
    )
    _add_line(msp, (x0, y0 + 22), (x1, y0 + 22), "TITLE_BLOCK")
    _add_line(msp, (x0, y0 + 44), (x1, y0 + 44), "TITLE_BLOCK")
    _add_line(msp, (x0 + 90, y0 + 22), (x0 + 90, y1), "TITLE_BLOCK")
    _add_text(msp, "UNIVERSITY CAD LAB - MECHANICAL", x0 + 4, y1 - 10, "TITLE_BLOCK", 3.5)
    _add_text(msp, f"TITLE: {ann['title']}", x0 + 4, y0 + 34, "TITLE_BLOCK", 3.0)
    _add_text(msp, f"MATERIAL: {ann['material']}", x0 + 4, y0 + 14, "TITLE_BLOCK", 2.5)
    _add_text(msp, f"SCALE: {ann['scale_text']}", x0 + 96, y0 + 14, "TITLE_BLOCK", 2.5)
    _add_text(msp, "DRAWN BY: CAD TEAM", x0 + 96, y0 + 34, "TITLE_BLOCK", 2.5)


def build_drawing(path: Path, part: dict, scale: float, ann: dict,
                  views: tuple[str, ...], part_name: str) -> None:
    doc = _new_doc()
    msp = doc.modelspace()
    if "front" in views:
        _draw_front(msp, part, VIEW_OFFSETS["front"], scale, ann)
    if "top" in views:
        _draw_top(msp, part, VIEW_OFFSETS["top"], scale)
    if "side" in views:
        _draw_side(msp, part, VIEW_OFFSETS["side"], scale)
    _draw_title_block(msp, ann)
    _add_text(msp, f"PART: {part_name}", 30, 275, "TEXT", 4.0)
    path.parent.mkdir(parents=True, exist_ok=True)
    doc.saveas(str(path))


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    specs = [
        # file name, part, scale, annotation set, views, part label
        ("A_orig.dxf", PART_A, 1.0, "v1", ("front", "top", "side"), "A"),
        ("A_annot.dxf", PART_A, 1.0, "v2", ("front", "top"), "A"),
        ("A_notch.dxf", PART_A_NOTCH, 1.0, "v2", ("front", "top", "side"), "A"),
        ("A_scale125.dxf", PART_A, 1.25, "v2", ("front", "top", "side"), "A"),
        ("A_scale080.dxf", PART_A, 0.80, "v2", ("front", "top"), "A"),
        ("B_orig.dxf", PART_B, 1.0, "v1", ("front", "top", "side"), "B"),
        ("B_scale110.dxf", PART_B, 1.10, "v2", ("front", "top", "side"), "B"),
    ]
    for name, part, scale, ann_key, views, part_name in specs:
        build_drawing(OUT_DIR / name, part, scale, ANNOTATIONS[ann_key], views, part_name)
        print("wrote", OUT_DIR / name)

    # Expected relationships used by the demo/evaluation.
    # k is defined as candidate size / query size (k > 1 => candidate is larger).
    labels = [
        {"query": "A_orig", "candidate": "A_annot", "class": "A", "k": 1.0,
         "note": "same geometry/size, annotations+one view differ"},
        {"query": "A_orig", "candidate": "A_notch", "class": "A", "k": 1.0,
         "note": "same part with tiny notch (tolerated)"},
        {"query": "A_orig", "candidate": "A_scale125", "class": "B", "k": 1.25,
         "note": "candidate is 1.25x query"},
        {"query": "A_orig", "candidate": "A_scale080", "class": "B", "k": 0.80,
         "note": "candidate is 0.80x query"},
        {"query": "A_scale125", "candidate": "A_annot", "class": "B", "k": 0.80,
         "note": "candidate is 0.80x query"},
        {"query": "A_scale080", "candidate": "A_notch", "class": "B", "k": 1.25,
         "note": "candidate is 1.25x query"},
        {"query": "A_scale125", "candidate": "A_notch", "class": "B", "k": 0.80,
         "note": "candidate is 0.80x query (tiny notch tolerated)"},
        {"query": "B_orig", "candidate": "B_scale110", "class": "B", "k": 1.10,
         "note": "candidate is 1.10x query"},
        {"query": "B_scale110", "candidate": "B_orig", "class": "B", "k": 0.9091,
         "note": "candidate is 0.909x query"},
        {"query": "A_orig", "candidate": "B_orig", "class": "D", "k": None,
         "note": "different part (L-bracket, 4 holes)"},
        {"query": "A_orig", "candidate": "B_scale110", "class": "D", "k": None,
         "note": "different part (scaled)"},
        {"query": "B_scale110", "candidate": "A_notch", "class": "D", "k": None,
         "note": "different part"},
    ]
    (OUT_DIR / "labels.json").write_text(
        json.dumps(label_manifest(specs, labels), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    (OUT_DIR / "labels.csv").write_text(
        "query,candidate,expected_class,expected_k,note\n"
        + "\n".join(
            f"{x['query']},{x['candidate']},{x['class']},{'' if x['k'] is None else x['k']},{x['note']}"
            for x in labels
        ),
        encoding="utf-8",
    )
    print(f"wrote labels for {len(labels)} pairs")


def label_manifest(specs, labels) -> dict:
    files = [s[0] for s in specs]
    return {
        "files": files,
        "pairs": labels,
        "notes": "Synthetic drawings generated by scripts/make_synthetic_drawings.py "
                 "(ezdxf). k = candidate size / query size for B-class pairs.",
    }


if __name__ == "__main__":
    main()
