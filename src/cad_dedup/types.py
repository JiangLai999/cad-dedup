# -*- coding: utf-8 -*-
"""Core data structures shared by the CAD drawing dedup PoC."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np


@dataclass
class Segment:
    """Straight 2D segment in drawing coordinates (mm after unit conversion)."""

    x1: float
    y1: float
    x2: float
    y2: float
    layer: str = "0"

    @property
    def length(self) -> float:
        return float(np.hypot(self.x2 - self.x1, self.y2 - self.y1))

    @property
    def midpoint(self) -> tuple[float, float]:
        return ((self.x1 + self.x2) / 2.0, (self.y1 + self.y2) / 2.0)


@dataclass
class Circle:
    """Circle in drawing coordinates (mm)."""

    cx: float
    cy: float
    r: float
    layer: str = "0"


@dataclass
class BBox:
    x0: float
    y0: float
    x1: float
    y1: float

    @property
    def width(self) -> float:
        return self.x1 - self.x0

    @property
    def height(self) -> float:
        return self.y1 - self.y0

    @property
    def diag(self) -> float:
        return float(np.hypot(self.width, self.height))

    @property
    def area(self) -> float:
        return max(0.0, self.width) * max(0.0, self.height)

    @property
    def center(self) -> tuple[float, float]:
        return ((self.x0 + self.x1) / 2.0, (self.y0 + self.y1) / 2.0)

    def intersection_area(self, other: "BBox") -> float:
        w = max(0.0, min(self.x1, other.x1) - max(self.x0, other.x0))
        h = max(0.0, min(self.y1, other.y1) - max(self.y0, other.y0))
        return w * h

    def contains_point(self, x: float, y: float, margin: float = 0.0) -> bool:
        return (self.x0 - margin) <= x <= (self.x1 + margin) and (self.y0 - margin) <= y <= (self.y1 + margin)

    def expand(self, amount: float) -> "BBox":
        return BBox(self.x0 - amount, self.y0 - amount, self.x1 + amount, self.y1 + amount)


@dataclass
class View:
    """One projection/view on a drawing sheet (after annotation stripping)."""

    idx: int
    segments: list[Segment] = field(default_factory=list)
    circles: list[Circle] = field(default_factory=list)
    bend_segments: list[Segment] = field(default_factory=list)
    bbox: BBox | None = None

    @property
    def n_entities(self) -> int:
        return len(self.segments) + len(self.circles)

    @property
    def diag(self) -> float:
        return self.bbox.diag if self.bbox else 0.0


@dataclass
class NormalizedView:
    """A view translated/rotated/scaled into a canonical frame.

    Normalized coordinates are roughly in [-0.5, 0.5] (bbox diagonal == 1).
    """

    idx: int
    segments: list[Segment] = field(default_factory=list)
    circles: list[Circle] = field(default_factory=list)
    bbox_orig: BBox | None = None
    theta_deg: float = 0.0
    scale: float = 1.0  # original bbox diagonal in mm
    n_bend_lines: int = 0


@dataclass
class ViewFingerprint:
    view_idx: int
    grid: np.ndarray  # (16, 16) float32 occupancy grid
    hu: np.ndarray  # (7,) log-scaled Hu moments
    fill_ratio: float
    aspect: float
    n_loops: int
    n_circles: int
    n_bend: int
    loop_areas: list[float] = field(default_factory=list)  # normalized by bbox area
    hole_xy: np.ndarray = field(default_factory=lambda: np.zeros((0, 2), dtype=np.float32))
    hole_r: np.ndarray = field(default_factory=lambda: np.zeros((0,), dtype=np.float32))
    scale: float = 1.0
    bbox_orig: BBox | None = None
    mask_ok: bool = True

    @property
    def n_holes(self) -> int:
        return len(self.hole_r)


@dataclass
class DrawingFeatures:
    path: str
    name: str
    units: str
    unit_to_mm: float
    views: list[ViewFingerprint] = field(default_factory=list)
    stats: dict = field(default_factory=dict)


@dataclass
class ViewPair:
    q_idx: int
    c_idx: int
    similarity: float
    scale_ratio: float


@dataclass
class MatchResult:
    query: str
    candidate: str
    score: float
    score_class: str  # A | B | C | D
    scale_k: float | None
    scale_consistency: float | None
    matched_views: int
    view_pairs: list[ViewPair] = field(default_factory=list)
    reason: str = ""

    def to_dict(self) -> dict:
        return {
            "query": self.query,
            "candidate": self.candidate,
            "score": round(self.score, 4),
            "class": self.score_class,
            "scale_k": None if self.scale_k is None else round(self.scale_k, 4),
            "scale_consistency": None if self.scale_consistency is None else round(self.scale_consistency, 4),
            "matched_views": self.matched_views,
            "view_pairs": [
                {"q": p.q_idx, "c": p.c_idx, "sim": round(p.similarity, 4), "k": round(p.scale_ratio, 4)}
                for p in self.view_pairs
            ],
            "reason": self.reason,
        }
