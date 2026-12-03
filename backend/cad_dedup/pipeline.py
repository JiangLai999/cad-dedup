# -*- coding: utf-8 -*-
"""End-to-end pipeline: DXF file -> views -> fingerprints -> search results."""
from __future__ import annotations

from pathlib import Path

from . import config
from .fingerprint.descriptors import fingerprint_view
from .geometry.normalize import normalize_view
from .geometry.views import build_views
from .ingest.dxf_loader import load_dxf
from .match.engine import match_drawings, search
from .types import DrawingFeatures, MatchResult, NormalizedView

__all__ = [
    "process_dxf", "process_dxf_full", "process_dir", "build_index", "search",
    "match_drawings",
]

DEFAULT_SKIP_DIRS = {"references", "data/external", ".venv", "__pycache__", ".git"}


def process_dxf_full(
    path: str | Path,
) -> tuple[DrawingFeatures, list[NormalizedView]]:
    """Read one DXF; return features plus the normalized views (for previews/reports)."""
    data = load_dxf(path)
    views = build_views(data["segments"], data["circles"], data["bend_segments"])
    fps = []
    norms: list[NormalizedView] = []
    for view in views:
        norm = normalize_view(view)
        if norm is None:
            continue
        fp = fingerprint_view(norm)
        if fp.mask_ok:
            fps.append(fp)
            norms.append(norm)
    stats = dict(data["stats"])
    stats["n_views"] = len(views)
    stats["n_views_fingerprinted"] = len(fps)
    stats["parse_ok"] = True
    stats["path"] = str(path)
    features = DrawingFeatures(
        path=str(path),
        name=Path(path).stem,
        units=data["units"],
        unit_to_mm=data["unit_to_mm"],
        views=fps,
        stats=stats,
    )
    return features, norms


def process_dxf(path: str | Path) -> DrawingFeatures:
    """Read one DXF and compute per-view fingerprints (annotation stripped)."""
    return process_dxf_full(path)[0]


def _iter_dxf(root: Path, recursive: bool = True) -> list[Path]:
    pattern = "**/*.dxf" if recursive else "*.dxf"
    files = [p for p in root.glob(pattern) if p.is_file()]
    skip = []
    for f in files:
        rel = f.relative_to(root).as_posix()
        if any(rel.startswith(skip_dir) or f"/{skip_dir}/" in f"/{rel}" for skip_dir in DEFAULT_SKIP_DIRS):
            continue
        skip.append(f)
    return sorted(skip)


def build_index(root: str | Path, recursive: bool = True) -> dict[str, DrawingFeatures]:
    """Index all DXF files below *root*; returns name -> features."""
    root = Path(root)
    index: dict[str, DrawingFeatures] = {}
    for path in _iter_dxf(root, recursive=recursive):
        try:
            features = process_dxf(path)
        except Exception as exc:  # noqa: BLE001 - report and keep going
            print(f"[skip] {path}: {type(exc).__name__}: {exc}")
            continue
        key = features.name
        if key in index:
            parent = Path(path).parent.name
            key = f"{parent}/{features.name}"
            features.name = key
        index[key] = features
    return index
