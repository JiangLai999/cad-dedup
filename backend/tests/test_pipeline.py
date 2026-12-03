# -*- coding: utf-8 -*-
"""End-to-end behaviour tests on the generated synthetic drawing set."""
from __future__ import annotations

from pathlib import Path

import pytest

from cad_dedup.ingest.dxf_loader import classify_layer, load_dxf
from cad_dedup.match.engine import match_drawings
from cad_dedup.pipeline import process_dxf

ROOT = Path(__file__).resolve().parents[2]
SYN = ROOT / "data" / "synthetic"
SAMPLES = ROOT / "data" / "samples"


def _feat(name: str):
    path = SYN / f"{name}.dxf"
    if not path.exists():
        pytest.skip(f"run scripts/make_synthetic_drawings.py first ({path} missing)")
    return process_dxf(path)


@pytest.fixture(scope="module")
def feats():
    if not SYN.exists() or not (SYN / "A_orig.dxf").exists():
        pytest.skip("synthetic data missing")
    names = ["A_orig", "A_annot", "A_notch", "A_scale125", "A_scale080", "B_orig", "B_scale110"]
    return {name: process_dxf(SYN / f"{name}.dxf") for name in names}


# ---------------------------------------------------------------------------
# ingest / annotation stripping
# ---------------------------------------------------------------------------
def test_layer_classification():
    assert classify_layer("OUTLINE") == "geometry"
    assert classify_layer("VISIBLE") == "geometry"
    assert classify_layer("DIM") == "annotation"
    assert classify_layer("DIMENSION") == "annotation"
    assert classify_layer("TITLE_BLOCK") == "frame"
    assert classify_layer("CENTER") == "center"
    assert classify_layer("HIDDEN") == "hidden"
    assert classify_layer("BEND") == "bend"
    assert classify_layer("标注") == "annotation"
    assert classify_layer("图框") == "frame"


def test_loader_strips_annotations(feats):
    data = load_dxf(SYN / "A_orig.dxf")
    assert data["units"] == "4"
    assert abs(data["unit_to_mm"] - 1.0) < 1e-9
    layers = {seg.layer for seg in data["segments"]}
    # Only geometric layers survive; annotation/frame/center/hidden layers are gone.
    assert layers <= {"OUTLINE", "HOLES"}
    assert data["stats"]["n_circles"] == 4  # 2 front holes + 2 top-view holes
    assert data["stats"]["n_bend_segments"] == 4


def test_unit_conversion_inch_sample():
    path = SAMPLES / "haiha_iso" / "CST-C-001_step_bearing.dxf"
    if not path.exists():
        pytest.skip("OSS sample not downloaded; run scripts/fetch_oss.py")
    data = load_dxf(path)
    assert data["units"] == "1"
    assert abs(data["unit_to_mm"] - 25.4) < 1e-9
    assert data["stats"]["n_segments"] > 10


# ---------------------------------------------------------------------------
# view segmentation
# ---------------------------------------------------------------------------
def test_view_counts(feats):
    assert len(feats["A_orig"].views) == 3
    assert len(feats["A_annot"].views) == 2  # side view omitted on purpose
    assert len(feats["B_orig"].views) == 3


def test_views_are_ordered_and_have_geometry(feats):
    for view in feats["A_orig"].views:
        assert view.bbox_orig is not None
        assert view.n_loops >= 1
        assert view.scale > 0


# ---------------------------------------------------------------------------
# matching / classification
# ---------------------------------------------------------------------------
def test_annotation_and_view_difference_is_class_a(feats):
    res = match_drawings(feats["A_orig"], feats["A_annot"])
    assert res.score_class == "A", res.reason
    assert res.score >= 0.90
    assert res.scale_k is not None and abs(res.scale_k - 1.0) <= 0.02


def test_tiny_notch_is_tolerated(feats):
    res = match_drawings(feats["A_orig"], feats["A_notch"])
    assert res.score_class == "A", res.reason
    assert res.score >= 0.95


def test_uniform_scale_variant_is_class_b_and_estimates_k(feats):
    res = match_drawings(feats["A_orig"], feats["A_scale125"])
    assert res.score_class == "B", res.reason
    assert res.scale_k is not None
    assert abs(res.scale_k - 1.25) / 1.25 <= 0.03

    res2 = match_drawings(feats["A_scale080"], feats["A_annot"])
    assert res2.score_class == "B", res2.reason
    assert abs(res2.scale_k - 1.25) / 1.25 <= 0.03  # candidate/query


def test_different_part_is_class_d(feats):
    res = match_drawings(feats["A_orig"], feats["B_orig"])
    assert res.score_class == "D", res.reason
    assert res.score < 0.80


def test_real_drawing_pair_is_not_identical():
    """The Agent-CAD baseline/edited pair is the same part with edits: not D."""
    base = SAMPLES / "agentcad" / "drawing_baseline.dxf"
    edited = SAMPLES / "agentcad" / "drawing_edited.dxf"
    if not (base.exists() and edited.exists()):
        pytest.skip("OSS samples not downloaded; run scripts/fetch_oss.py")
    f1, f2 = process_dxf(base), process_dxf(edited)
    res = match_drawings(f1, f2)
    assert res.score_class in ("A", "B", "C"), res.reason
    assert res.matched_views >= 1
