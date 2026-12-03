# -*- coding: utf-8 -*-
"""Run the PoC demo on synthetic + OSS sample drawings.

Usage:
    .venv/Scripts/python.exe scripts/run_demo.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from cad_dedup.match.engine import search  # noqa: E402
from cad_dedup.pipeline import build_index, process_dxf  # noqa: E402

SYN = ROOT / "data" / "synthetic"
SAMPLES = ROOT / "data" / "samples"
OUT = ROOT / "outputs"


def inspect_drawings(index: dict) -> None:
    print("\n=== indexed drawings ===")
    for name, feat in sorted(index.items()):
        print(
            f"{name:<22} views={len(feat.views):<2} units={feat.units:<2} "
            f"entities={feat.stats.get('n_segments', 0)}L/{feat.stats.get('n_circles', 0)}C "
            f"bends={feat.stats.get('n_bend_segments', 0)}"
        )


def main() -> int:
    OUT.mkdir(exist_ok=True)
    index = {}
    for root in (SYN, SAMPLES):
        if root.exists():
            index.update(build_index(root))
    if not index:
        print("no DXF files found; run scripts/make_synthetic_drawings.py first")
        return 1
    inspect_drawings(index)

    labels_path = SYN / "labels.json"
    if not labels_path.exists():
        print("labels.json missing")
        return 1
    labels = json.loads(labels_path.read_text(encoding="utf-8"))["pairs"]

    print("\n=== search demo (top-5 per query) ===")
    queries = sorted({x["query"] for x in labels})
    all_results = {}
    for qname in queries:
        query = index[qname]
        results = search(query, index, top_n=20)
        all_results[qname] = results
        print(f"\nquery: {qname}  ({len(query.views)} views)")
        for rank, r in enumerate(results[:5], 1):
            k = "" if r.scale_k is None else f" k={r.scale_k:.3f}"
            print(f"  {rank}. {r.candidate:<22} score={r.score:.3f} class={r.score_class}{k}")
            print(f"     {r.reason}")

    # ---- evaluate against expected labels ---------------------------------
    print("\n=== evaluation vs synthetic labels ===")
    rows = []
    n_ok = 0
    k_errors = []
    for item in labels:
        qname, cname = item["query"], item["candidate"]
        expected = item["class"]
        expected_k = item.get("k")
        hit = next((r for r in all_results[qname] if r.candidate == cname), None)
        if hit is None:
            predicted, predicted_k, ok = "MISS", None, False
        else:
            predicted, predicted_k = hit.score_class, hit.scale_k
            ok = predicted == expected
            if ok and expected == "B" and expected_k:
                k_ok = predicted_k is not None and abs(predicted_k - expected_k) / expected_k <= 0.05
                ok = bool(k_ok)
                if predicted_k is not None:
                    k_errors.append(abs(predicted_k - expected_k) / expected_k)
        n_ok += int(ok)
        rows.append({
            "query": qname, "candidate": cname, "expected": expected,
            "expected_k": expected_k, "predicted": predicted,
            "predicted_k": None if hit is None or hit.scale_k is None else round(hit.scale_k, 4),
            "score": None if hit is None else round(hit.score, 4), "ok": ok,
        })
        k_txt = "" if expected_k is None else f" k_true={expected_k}"
        print(f"  {'OK ' if ok else 'XX '} {qname:<14} -> {cname:<14} expected={expected}{k_txt} "
              f"predicted={predicted} score={rows[-1]['score']}")

    total = len(labels)
    print(f"\nclass+scale correctness: {n_ok}/{total} = {n_ok / total:.1%}")
    if k_errors:
        print(f"scale estimate error: mean={sum(k_errors) / len(k_errors):.2%}, max={max(k_errors):.2%}")

    payload = {
        "index": {
            name: {
                "path": feat.path,
                "units": feat.units,
                "n_views": len(feat.views),
                "stats": {k: v for k, v in feat.stats.items() if not isinstance(v, dict)},
            }
            for name, feat in index.items()
        },
        "queries": {
            qname: [r.to_dict() for r in results[:10]]
            for qname, results in all_results.items()
        },
        "evaluation": rows,
        "summary": {
            "pairs": total,
            "correct": n_ok,
            "accuracy": round(n_ok / total, 4),
            "mean_scale_error": round(sum(k_errors) / len(k_errors), 4) if k_errors else None,
        },
    }
    out_path = OUT / "demo_results.json"
    out_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8",
    )

    md_lines = [
        "# CAD 图纸查重 PoC — 演示结果",
        "",
        f"- 索引图纸数：{len(index)}",
        f"- 标注对：{total}，类别+比例正确：{n_ok}（{n_ok / total:.1%}）",
    ]
    if k_errors:
        md_lines.append(f"- 等比估计误差：mean={sum(k_errors) / len(k_errors):.2%}, max={max(k_errors):.2%}")
    md_lines += ["", "## 评测明细", "", "| query | candidate | 期望 | 预测 | score | k_预测 | 通过 |",
                 "|---|---|---|---|---|---|---|"]
    for row in rows:
        pred_k = "—" if row["predicted_k"] is None else row["predicted_k"]
        md_lines.append(
            f"| {row['query']} | {row['candidate']} | {row['expected']} | {row['predicted']} | "
            f"{row['score']} | {pred_k} | {'✅' if row['ok'] else '❌'} |"
        )
    md_lines += ["", "## Top-3 检索示例", ""]
    for qname in queries:
        md_lines.append(f"### query: {qname}")
        md_lines.append("")
        for rank, r in enumerate(all_results[qname][:3], 1):
            k = "" if r.scale_k is None else f" k={r.scale_k:.3f}"
            md_lines.append(f"{rank}. `{r.candidate}` — score={r.score:.3f}, class={r.score_class}{k}")
        md_lines.append("")
    (OUT / "demo_summary.md").write_text("\n".join(md_lines), encoding="utf-8")
    print(f"wrote {out_path} and {OUT / 'demo_summary.md'}")
    return 0 if n_ok / total >= 0.8 else 2


if __name__ == "__main__":
    sys.exit(main())
