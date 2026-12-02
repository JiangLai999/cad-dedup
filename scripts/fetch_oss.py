# -*- coding: utf-8 -*-
"""Download open-source sample data and reference projects for the PoC.

This machine's shell has no working git/curl TLS path, but Python's urllib does,
so this script fetches raw files from GitHub / Hugging Face and records a
manifest with sizes, sha256 and license notes.

Usage:
    .venv/Scripts/python.exe scripts/fetch_oss.py
    .venv/Scripts/python.exe scripts/fetch_oss.py --only ref
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
REF_DIR = ROOT / "references"
MANIFEST = ROOT / "references" / "MANIFEST.json"

USER_AGENT = "cad-dedup-poc-fetch/0.1 (research; local use)"
TIMEOUT = 90

# name, url, destination (relative to project root), license note, group
SOURCES = [
    # ---------------- real sample drawings (local test data only) ----------------
    ("haiha_plate_dxf", "https://raw.githubusercontent.com/haiha-ux/cad-sample-tests/main/bai_a/CST-A-001_mounting_plate.dxf",
     "data/samples/haiha_iso/CST-A-001_mounting_plate.dxf", "no license file (test only, do not redistribute)", "data"),
    ("haiha_bearing_dxf", "https://raw.githubusercontent.com/haiha-ux/cad-sample-tests/main/bai_c/CST-C-001_step_bearing.dxf",
     "data/samples/haiha_iso/CST-C-001_step_bearing.dxf", "no license file (test only, do not redistribute)", "data"),
    ("haiha_readme", "https://raw.githubusercontent.com/haiha-ux/cad-sample-tests/main/README.md",
     "data/samples/haiha_iso/README.upstream.md", "no license file (test only)", "data"),
    ("agentcad_plate_dxf", "https://raw.githubusercontent.com/Jane-o-O-o-O/Agent-CAD/main/docs/refactor/assets/extension/mounting-plate-8.dxf",
     "data/samples/agentcad/ mounting-plate-8.dxf".replace(" ", ""), "MIT (Agent-CAD repo)", "data"),
    ("agentcad_drawing_base_dxf", "https://raw.githubusercontent.com/Jane-o-O-o-O/Agent-CAD/main/docs/refactor/assets/extension/live-edit/baseline/drawing.dxf",
     "data/samples/agentcad/drawing_baseline.dxf", "MIT (Agent-CAD repo)", "data"),
    ("agentcad_drawing_edit_dxf", "https://raw.githubusercontent.com/Jane-o-O-o-O/Agent-CAD/main/docs/refactor/assets/extension/live-edit/edited/drawing.dxf",
     "data/samples/agentcad/drawing_edited.dxf", "MIT (Agent-CAD repo)", "data"),
    ("librecad_dim_dxf", "https://raw.githubusercontent.com/librecad/LibreCAD/master/librecad/res/dxf/dim_sample.dxf",
     "data/samples/librecad/dim_sample.dxf", "GPL-2.0 (LibreCAD; local test only)", "data"),

    # ---------------- public dataset subset (raster drawings) ----------------
    ("hf_part10_d01_1", "https://huggingface.co/datasets/jcrzd/engineering-drawings/resolve/main/Part10_D01_1.jpg",
     "data/external/hf_engineering_drawings/Part10_D01_1.jpg", "license not declared on dataset card (evaluation only)", "data"),
    ("hf_part10_d01_2", "https://huggingface.co/datasets/jcrzd/engineering-drawings/resolve/main/Part10_D01_2.jpg",
     "data/external/hf_engineering_drawings/Part10_D01_2.jpg", "license not declared on dataset card (evaluation only)", "data"),
    ("hf_part10_d01_3", "https://huggingface.co/datasets/jcrzd/engineering-drawings/resolve/main/Part10_D01_3.jpg",
     "data/external/hf_engineering_drawings/Part10_D01_3.jpg", "license not declared on dataset card (evaluation only)", "data"),
    ("hf_part10_m01_1", "https://huggingface.co/datasets/jcrzd/engineering-drawings/resolve/main/Part10_M01_1.jpg",
     "data/external/hf_engineering_drawings/Part10_M01_1.jpg", "license not declared on dataset card (evaluation only)", "data"),
    ("hf_part10_m01_2", "https://huggingface.co/datasets/jcrzd/engineering-drawings/resolve/main/Part10_M01_2.jpg",
     "data/external/hf_engineering_drawings/Part10_M01_2.jpg", "license not declared on dataset card (evaluation only)", "data"),
    ("hf_part10_m01_3", "https://huggingface.co/datasets/jcrzd/engineering-drawings/resolve/main/Part10_M01_3.jpg",
     "data/external/hf_engineering_drawings/Part10_M01_3.jpg", "license not declared on dataset card (evaluation only)", "data"),
    ("hf_part10_s01_1", "https://huggingface.co/datasets/jcrzd/engineering-drawings/resolve/main/Part10_S01_1.jpg",
     "data/external/hf_engineering_drawings/Part10_S01_1.jpg", "license not declared on dataset card (evaluation only)", "data"),
    ("hf_part10_s01_2", "https://huggingface.co/datasets/jcrzd/engineering-drawings/resolve/main/Part10_S01_2.jpg",
     "data/external/hf_engineering_drawings/Part10_S01_2.jpg", "license not declared on dataset card (evaluation only)", "data"),
    ("hf_part10_s01_3", "https://huggingface.co/datasets/jcrzd/engineering-drawings/resolve/main/Part10_S01_3.jpg",
     "data/external/hf_engineering_drawings/Part10_S01_3.jpg", "license not declared on dataset card (evaluation only)", "data"),
    ("hf_part10_t01_1", "https://huggingface.co/datasets/jcrzd/engineering-drawings/resolve/main/Part10_T01_1.jpg",
     "data/external/hf_engineering_drawings/Part10_T01_1.jpg", "license not declared on dataset card (evaluation only)", "data"),
    ("hf_part10_t01_2", "https://huggingface.co/datasets/jcrzd/engineering-drawings/resolve/main/Part10_T01_2.jpg",
     "data/external/hf_engineering_drawings/Part10_T01_2.jpg", "license not declared on dataset card (evaluation only)", "data"),
    ("hf_part10_t01_3", "https://huggingface.co/datasets/jcrzd/engineering-drawings/resolve/main/Part10_T01_3.jpg",
     "data/external/hf_engineering_drawings/Part10_T01_3.jpg", "license not declared on dataset card (evaluation only)", "data"),
    ("hf_part10_db01_1", "https://huggingface.co/datasets/jcrzd/engineering-drawings/resolve/main/Part10_DB01_1.jpg",
     "data/external/hf_engineering_drawings/Part10_DB01_1.jpg", "license not declared on dataset card (evaluation only)", "data"),
    ("hf_part10_db01_2", "https://huggingface.co/datasets/jcrzd/engineering-drawings/resolve/main/Part10_DB01_2.jpg",
     "data/external/hf_engineering_drawings/Part10_DB01_2.jpg", "license not declared on dataset card (evaluation only)", "data"),
    ("hf_part10_perfect_1", "https://huggingface.co/datasets/jcrzd/engineering-drawings/resolve/main/Part10_PERFECT_1.jpg",
     "data/external/hf_engineering_drawings/Part10_PERFECT_1.jpg", "license not declared on dataset card (evaluation only)", "data"),
    ("hf_part10_perfect_2", "https://huggingface.co/datasets/jcrzd/engineering-drawings/resolve/main/Part10_PERFECT_2.jpg",
     "data/external/hf_engineering_drawings/Part10_PERFECT_2.jpg", "license not declared on dataset card (evaluation only)", "data"),

    # ---------------- reference implementations (study only) ----------------
    ("dc_readme", "https://raw.githubusercontent.com/Hiram31/Drawing-Checker/main/README.md",
     "references/drawing-checker/README.md", "no repo license (reference only)", "ref"),
    ("dc_citation", "https://raw.githubusercontent.com/Hiram31/Drawing-Checker/main/CITATION.cff",
     "references/drawing-checker/CITATION.cff", "no repo license (reference only)", "ref"),
    ("dc_requirements", "https://raw.githubusercontent.com/Hiram31/Drawing-Checker/main/requirements.txt",
     "references/drawing-checker/requirements.txt", "no repo license (reference only)", "ref"),
    ("dc_pipeline_yolo_llm", "https://raw.githubusercontent.com/Hiram31/Drawing-Checker/main/pipeline/drawing_checker_yolo_GPT.py",
     "references/drawing-checker/pipeline/drawing_checker_yolo_GPT.py", "no repo license (reference only)", "ref"),
    ("dc_pipeline_full_img", "https://raw.githubusercontent.com/Hiram31/Drawing-Checker/main/pipeline/drawing_checker_full_img.py",
     "references/drawing-checker/pipeline/drawing_checker_full_img.py", "no repo license (reference only)", "ref"),
    ("dc_model_predict", "https://raw.githubusercontent.com/Hiram31/Drawing-Checker/main/model/predict.py",
     "references/drawing-checker/model/predict.py", "no repo license (reference only)", "ref"),
    ("dc_model_dataset", "https://raw.githubusercontent.com/Hiram31/Drawing-Checker/main/model/dataset.yaml",
     "references/drawing-checker/model/dataset.yaml", "no repo license (reference only)", "ref"),
    ("dc_sample_ref_png", "https://raw.githubusercontent.com/Hiram31/Drawing-Checker/main/images/ref_images/base_ref.png",
     "references/drawing-checker/images/base_ref.png", "no repo license (reference only)", "ref"),
    ("dc_sample_target_png", "https://raw.githubusercontent.com/Hiram31/Drawing-Checker/main/images/target_images/base_target.png",
     "references/drawing-checker/images/base_target.png", "no repo license (reference only)", "ref"),

    ("t409_main", "https://raw.githubusercontent.com/tanim409/ai-assisted-engineering-drawing-comparison-system/main/backend/main.py",
     "references/tanim409/backend/main.py", "no repo license (reference only)", "ref"),
    ("t409_comparison_engine", "https://raw.githubusercontent.com/tanim409/ai-assisted-engineering-drawing-comparison-system/main/backend/services/comparison_engine.py",
     "references/tanim409/backend/services/comparison_engine.py", "no repo license (reference only)", "ref"),
    ("t409_page_matcher", "https://raw.githubusercontent.com/tanim409/ai-assisted-engineering-drawing-comparison-system/main/backend/services/page_matcher.py",
     "references/tanim409/backend/services/page_matcher.py", "no repo license (reference only)", "ref"),
    ("t409_align", "https://raw.githubusercontent.com/tanim409/ai-assisted-engineering-drawing-comparison-system/main/backend/services/align.py",
     "references/tanim409/backend/services/align.py", "no repo license (reference only)", "ref"),
    ("t409_diff", "https://raw.githubusercontent.com/tanim409/ai-assisted-engineering-drawing-comparison-system/main/backend/services/diff.py",
     "references/tanim409/backend/services/diff.py", "no repo license (reference only)", "ref"),
    ("t409_classify", "https://raw.githubusercontent.com/tanim409/ai-assisted-engineering-drawing-comparison-system/main/backend/services/classify.py",
     "references/tanim409/backend/services/classify.py", "no repo license (reference only)", "ref"),
    ("t409_pdf_pages", "https://raw.githubusercontent.com/tanim409/ai-assisted-engineering-drawing-comparison-system/main/backend/services/pdf_pages.py",
     "references/tanim409/backend/services/pdf_pages.py", "no repo license (reference only)", "ref"),
    ("t409_schema", "https://raw.githubusercontent.com/tanim409/ai-assisted-engineering-drawing-comparison-system/main/backend/schemas/drawing_schema.py",
     "references/tanim409/backend/schemas/drawing_schema.py", "no repo license (reference only)", "ref"),
    ("t409_router", "https://raw.githubusercontent.com/tanim409/ai-assisted-engineering-drawing-comparison-system/main/backend/router/drawings.py",
     "references/tanim409/backend/router/drawings.py", "no repo license (reference only)", "ref"),
    ("t409_docker", "https://raw.githubusercontent.com/tanim409/ai-assisted-engineering-drawing-comparison-system/main/docker-compose.yml",
     "references/tanim409/docker-compose.yml", "no repo license (reference only)", "ref"),

    ("b2c_readme", "https://raw.githubusercontent.com/alexvalgui/blueprint2cad/main/README.md",
     "references/blueprint2cad/README.md", "no repo license (reference only)", "ref"),
    ("b2c_hlr", "https://raw.githubusercontent.com/alexvalgui/blueprint2cad/main/vfms/src/rendering/hlr_worker.py",
     "references/blueprint2cad/vfms/src/rendering/hlr_worker.py", "no repo license (reference only)", "ref"),
    ("b2c_render_png", "https://raw.githubusercontent.com/alexvalgui/blueprint2cad/main/vfms/src/rendering/render_png.py",
     "references/blueprint2cad/vfms/src/rendering/render_png.py", "no repo license (reference only)", "ref"),
    ("b2c_multiview", "https://raw.githubusercontent.com/alexvalgui/blueprint2cad/main/vfms/src/extractor/multiview_extract.py",
     "references/blueprint2cad/vfms/src/extractor/multiview_extract.py", "no repo license (reference only)", "ref"),
    ("b2c_features", "https://raw.githubusercontent.com/alexvalgui/blueprint2cad/main/vfms/src/extractor/feature_extractor.py",
     "references/blueprint2cad/vfms/src/extractor/feature_extractor.py", "no repo license (reference only)", "ref"),
    ("b2c_run", "https://raw.githubusercontent.com/alexvalgui/blueprint2cad/main/vlms/src/benchmark/run.py",
     "references/blueprint2cad/vlms/src/benchmark/run.py", "no repo license (reference only)", "ref"),
    ("b2c_tasks", "https://raw.githubusercontent.com/alexvalgui/blueprint2cad/main/vlms/src/benchmark/tasks.py",
     "references/blueprint2cad/vlms/src/benchmark/tasks.py", "no repo license (reference only)", "ref"),

    # MIT-licensed skill repos: useful structure + DXF tooling
    ("skill_d2m_license", "https://raw.githubusercontent.com/Anson2251/cad-drawing-to-model-skill/main/LICENSE",
     "references/cad-drawing-to-model/LICENSE", "MIT", "ref"),
    ("skill_d2m_readme", "https://raw.githubusercontent.com/Anson2251/cad-drawing-to-model-skill/main/README.md",
     "references/cad-drawing-to-model/README.md", "MIT", "ref"),
    ("skill_d2m_skill", "https://raw.githubusercontent.com/Anson2251/cad-drawing-to-model-skill/main/skills/cad-drawing-to-model/SKILL.md",
     "references/cad-drawing-to-model/skills/cad-drawing-to-model/SKILL.md", "MIT", "ref"),
    ("skill_d2m_reading", "https://raw.githubusercontent.com/Anson2251/cad-drawing-to-model-skill/main/skills/cad-drawing-to-model/reading-drawings.md",
     "references/cad-drawing-to-model/skills/cad-drawing-to-model/reading-drawings.md", "MIT", "ref"),
    ("skill_d2m_render_dxf", "https://raw.githubusercontent.com/Anson2251/cad-drawing-to-model-skill/main/skills/cad-drawing-to-model/tools/render_dxf.py",
     "references/cad-drawing-to-model/skills/cad-drawing-to-model/tools/render_dxf.py", "MIT", "ref"),
    ("skill_d2m_export", "https://raw.githubusercontent.com/Anson2251/cad-drawing-to-model-skill/main/skills/cad-drawing-to-model/tools/export_drawing.py",
     "references/cad-drawing-to-model/skills/cad-drawing-to-model/tools/export_drawing.py", "MIT", "ref"),
    ("skill_mcs_license", "https://raw.githubusercontent.com/capwitf/mechanical-cad-skills/main/LICENSE",
     "references/mechanical-cad-skills/LICENSE", "MIT", "ref"),
    ("skill_mcs_readme", "https://raw.githubusercontent.com/capwitf/mechanical-cad-skills/main/README.md",
     "references/mechanical-cad-skills/README.md", "MIT", "ref"),
    ("skill_mcs_region_compare", "https://raw.githubusercontent.com/capwitf/mechanical-cad-skills/main/cad-region-compare/SKILL.md",
     "references/mechanical-cad-skills/cad-region-compare/SKILL.md", "MIT", "ref"),
    ("skill_mcs_compare_script", "https://raw.githubusercontent.com/capwitf/mechanical-cad-skills/main/cad-region-compare/scripts/compare_regions.py",
     "references/mechanical-cad-skills/cad-region-compare/scripts/compare_regions.py", "MIT", "ref"),
    ("skill_mcs_reference_match", "https://raw.githubusercontent.com/capwitf/mechanical-cad-skills/main/cad-reference-match/SKILL.md",
     "references/mechanical-cad-skills/cad-reference-match/SKILL.md", "MIT", "ref"),
    ("audit_license", "https://raw.githubusercontent.com/oliver104207-cmyk/cad-drawing-audit/main/LICENSE",
     "references/cad-drawing-audit/LICENSE", "MIT", "ref"),
    ("audit_readme", "https://raw.githubusercontent.com/oliver104207-cmyk/cad-drawing-audit/main/README.md",
     "references/cad-drawing-audit/README.md", "MIT", "ref"),
    ("audit_script", "https://raw.githubusercontent.com/oliver104207-cmyk/cad-drawing-audit/main/audit.py",
     "references/cad-drawing-audit/audit.py", "MIT", "ref"),
    ("audit_known_failures", "https://raw.githubusercontent.com/oliver104207-cmyk/cad-drawing-audit/main/docs/known-failures.md",
     "references/cad-drawing-audit/docs/known-failures.md", "MIT", "ref"),
]

REPOS = [
    "haiha-ux/cad-sample-tests",
    "Jane-o-O-o-O/Agent-CAD",
    "librecad/LibreCAD",
    "Hiram31/Drawing-Checker",
    "tanim409/ai-assisted-engineering-drawing-comparison-system",
    "alexvalgui/blueprint2cad",
    "Anson2251/cad-drawing-to-model-skill",
    "capwitf/mechanical-cad-skills",
    "oliver104207-cmyk/cad-drawing-audit",
]


def http_get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
        return resp.read()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_manifest() -> dict:
    if MANIFEST.exists():
        try:
            return json.loads(MANIFEST.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"files": {}, "repos": {}}


def save_manifest(m: dict) -> None:
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")


def fetch_repo_meta() -> dict:
    """Record license/default branch/head commit for each upstream repo (best effort)."""
    meta = {}
    for repo in REPOS:
        try:
            info = json.loads(http_get(f"https://api.github.com/repos/{repo}"))
            branch = info.get("default_branch", "main")
            commit = json.loads(
                http_get(f"https://api.github.com/repos/{repo}/commits/{branch}")
            ).get("sha", "")
            meta[repo] = {
                "license": (info.get("license") or {}).get("spdx_id"),
                "default_branch": branch,
                "head_sha": commit[:12],
                "archived": info.get("archived"),
                "size_kb": info.get("size"),
            }
        except Exception as exc:  # noqa: BLE001 - best effort
            meta[repo] = {"error": str(exc)}
        time.sleep(0.3)
    return meta


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", choices=["data", "ref", "all"], default="all")
    ap.add_argument("--force", action="store_true", help="re-download existing files")
    args = ap.parse_args()

    manifest = load_manifest()
    manifest.setdefault("files", {})
    manifest.setdefault("repos", {})

    if not manifest["repos"]:
        print("fetching repo metadata ...")
        manifest["repos"] = fetch_repo_meta()

    total_new = 0
    for name, url, rel, license_note, group in SOURCES:
        if args.only != "all" and group != args.only:
            continue
        dest = ROOT / rel
        rec = manifest["files"].get(rel) or {}
        if dest.exists() and dest.stat().st_size > 0 and not args.force:
            print(f"[cached] {rel} ({dest.stat().st_size} B)")
            continue
        print(f"[fetch ] {rel}")
        try:
            data = http_get(url)
        except urllib.error.HTTPError as exc:
            print(f"  !! HTTP {exc.code} {url}")
            continue
        except Exception as exc:  # noqa: BLE001
            print(f"  !! {exc} {url}")
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        total_new += len(data)
        manifest["files"][rel] = {
            "name": name,
            "url": url,
            "bytes": len(data),
            "sha256": sha256_bytes(data),
            "license": license_note,
            "group": group,
        }
        save_manifest(manifest)
        print(f"  ok {len(data)} B")

    save_manifest(manifest)
    print(f"\ndone. new bytes: {total_new}")
    print(f"manifest: {MANIFEST.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
