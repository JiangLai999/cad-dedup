# -*- coding: utf-8 -*-
"""Tiny CLI for the PoC.

Examples (from the project root):
    .venv/Scripts/python.exe -m cad_dedup.cli inspect data/synthetic
    .venv/Scripts/python.exe -m cad_dedup.cli search data/synthetic/A_orig.dxf \
        --index-dir data/synthetic --top 5
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Allow running from a source checkout without installing the package.
SRC = Path(__file__).resolve().parents[1]
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from cad_dedup.match.engine import search  # noqa: E402
from cad_dedup.pipeline import build_index, process_dxf  # noqa: E402


def _fmt(r) -> str:
    k = "" if r.scale_k is None else f" k={r.scale_k:.3f}"
    return f"{r.candidate:<28} score={r.score:.3f} class={r.score_class}{k}"


def cmd_inspect(args) -> int:
    root = Path(args.path)
    files = [root] if root.is_file() else sorted(root.rglob("*.dxf"))
    if not files:
        print("no DXF files found")
        return 1
    for path in files:
        try:
            feat = process_dxf(path)
        except Exception as exc:  # noqa: BLE001
            print(f"{path}: FAIL {type(exc).__name__}: {exc}")
            continue
        print(f"\n{path}  units={feat.units}  views={len(feat.views)}")
        for view in feat.views:
            print(f"  view{view.view_idx}: loops={view.n_loops} circles={view.n_circles} "
                  f"bends={view.n_bend} scale={view.scale:.2f} "
                  f"areas={[round(a, 3) for a in view.loop_areas[:4]]}")
    return 0


def cmd_search(args) -> int:
    query = process_dxf(args.query)
    index = build_index(args.index_dir)
    print(f"query: {query.name} ({len(query.views)} views); index size: {len(index)}")
    results = search(query, index, top_n=args.top)
    for rank, r in enumerate(results, 1):
        print(f"{rank:>2}. {_fmt(r)}")
        print(f"    {r.reason}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="CAD drawing dedup PoC")
    sub = parser.add_subparsers(dest="command", required=True)

    p_inspect = sub.add_parser("inspect", help="inspect DXF files / a directory")
    p_inspect.add_argument("path")
    p_inspect.set_defaults(func=cmd_inspect)

    p_search = sub.add_parser("search", help="search similar drawings")
    p_search.add_argument("query", help="query DXF file")
    p_search.add_argument("--index-dir", default="data/synthetic")
    p_search.add_argument("--top", type=int, default=5)
    p_search.set_defaults(func=cmd_search)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
