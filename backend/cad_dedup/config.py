# -*- coding: utf-8 -*-
"""Tunable configuration for the drawing dedup PoC.

Every threshold here is a *starting point* that must be calibrated on a real
labelled set (same-size / proportional / similar / different). See docs in
`docs/architecture.md` and `CAD图纸查重可行性调研-2026-12.md`.
"""
from __future__ import annotations

# ---------------------------------------------------------------------------
# Layer / entity classification keys (lower-case substrings)
# ---------------------------------------------------------------------------
ANNOTATION_LAYER_KEYS = (
    "dim", "dimension", "text", "note", "leader", "tolerance", "tol",
    "gdt", "g&t", "hatch", "anno", "symbol", "标注", "尺寸", "文字",
    "技术要求", "明细", "符号", "符号标注",
)
FRAME_LAYER_KEYS = (
    "frame", "border", "title", "tb", "图纸框", "图框", "标题栏", "标题",
    "会签", "sign",
)
CENTER_LAYER_KEYS = ("center", "centre", "中心", "中心线")
HIDDEN_LAYER_KEYS = ("hidden", "dashed", "虚线", "隐藏")
BEND_LAYER_KEYS = ("bend", "fold", "折弯", "弯折", "折线")

# Entity types that are never geometry.
ANNOTATION_ENTITY_TYPES = {
    "DIMENSION", "TEXT", "MTEXT", "LEADER", "MULTILEADER", "MLEADER",
    "TOLERANCE", "ATTDEF", "ATTRIB", "HATCH", "SOLID", "POINT", "IMAGE",
    "WIPEOUT", "VIEWPORT", "3DFACE", "REGION", "BODY",
}
# Entity types that are converted to polylines.
CURVE_ENTITY_TYPES = {
    "LINE", "LWPOLYLINE", "POLYLINE", "ARC", "ELLIPSE", "SPLINE", "CIRCLE",
}

# ---------------------------------------------------------------------------
# Geometry / view segmentation
# ---------------------------------------------------------------------------
UNIT_TO_MM = {
    0: 1.0,      # unitless -> assume mm
    1: 25.4,     # inches
    2: 304.8,    # feet
    4: 1.0,      # millimetres
    5: 10.0,     # centimetres
    6: 1000.0,   # metres
    10: 914.4,   # yards
    14: 100.0,   # decimetres
}

# Endpoint clustering tolerance: max(ratio * sheet diagonal, min_mm)
VIEW_ENDPOINT_TOL_RATIO = 0.002
VIEW_ENDPOINT_TOL_MIN_MM = 0.05
# Drop components smaller than this fraction of the sheet diagonal.
VIEW_MIN_COMPONENT_DIAG_RATIO = 0.02
# Drop views smaller than this fraction of the sheet diagonal.
VIEW_MIN_VIEW_DIAG_RATIO = 0.05
# A component is absorbed by a cluster if this share of its bbox overlaps.
VIEW_CLUSTER_OVERLAP_RATIO = 0.3

# ---------------------------------------------------------------------------
# Normalization / rasterization
# ---------------------------------------------------------------------------
MASK_SIZE = 96
GRID_SIZE = 16
MASK_LINE_WIDTH = 2
BEND_EXCLUDE_FROM_GEOMETRY = True

# ---------------------------------------------------------------------------
# Similarity weights
# ---------------------------------------------------------------------------
VIEW_SIM_WEIGHTS = {
    "grid": 0.40,
    "hu": 0.20,
    "topology": 0.20,
    "holes": 0.20,
}
# S = mean*weighted_mean_view_sim + max*best_view_sim + coverage*view_coverage
# (weighted mean by view area so that small side views cannot dominate)
DRAWING_SIM_WEIGHTS = {
    "mean": 0.65,
    "max": 0.15,
    "coverage": 0.20,
}
# A view pair below this similarity is not counted as a matched view.
MATCH_VIEW_MIN_SIM = 0.45
# View pairs used for scale estimation must be at least this similar.
SCALE_VIEW_MIN_SIM = 0.60

# ---------------------------------------------------------------------------
# Classification (business equivalence) thresholds
# ---------------------------------------------------------------------------
CLASS_A_MIN_SCORE = 0.93      # same size / small tolerable differences
CLASS_B_MIN_SCORE = 0.93      # proportional variant (k != 1)
CLASS_B_MAX_SCALE_DEV = 0.05  # max relative deviation of per-view k from median
CLASS_C_MIN_SCORE = 0.80      # similar (redraw / modify)
SCALE_UNITY_TOL = 0.02        # |k - 1| <= 2%  => same physical size
