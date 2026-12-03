# -*- coding: utf-8 -*-
"""Self-contained HTML diff report with view overlay images (base64 embedded)."""
from __future__ import annotations

import base64
import html
import io
from datetime import datetime, timezone

from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Drawing, Feedback, MatchJob, MatchResult
from app.services.fingerprints import mask_from_b64
from app.services.storage import StorageBackend


_CLASS_LABELS = {
    "A": ("A 同件同尺寸", "#389e0d"),
    "B": ("B 等比相似件", "#1677ff"),
    "C": ("C 非等比相似件", "#d48806"),
    "D": ("D 不同件", "#cf1322"),
}


def _overlay_png_b64(query_mask: str, candidate_mask: str) -> str:
    import numpy as np

    q = mask_from_b64(query_mask)
    c = mask_from_b64(candidate_mask)
    if q.shape != c.shape:
        size = min(q.shape[0], c.shape[0])
        q, c = q[:size, :size], c[:size, :size]
    scale = 3
    rgb = np.full((q.shape[0], q.shape[1], 3), 255, dtype=np.uint8)
    q_only = (q > 0.5) & ~(c > 0.5)
    c_only = (c > 0.5) & ~(q > 0.5)
    overlap = (q > 0.5) & (c > 0.5)
    rgb[q_only] = (22, 119, 255)
    rgb[c_only] = (250, 84, 28)
    rgb[overlap] = (20, 20, 20)
    image = Image.fromarray(rgb, mode="RGB").resize(
        (rgb.shape[1] * scale, rgb.shape[0] * scale), Image.NEAREST
    )
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("ascii")


def generate_report(db: Session, storage: StorageBackend, match: MatchResult) -> str:
    key = f"reports/{match.id}.html"
    if storage.exists(key):
        return storage.read_bytes(key).decode("utf-8")

    job = db.get(MatchJob, match.job_id)
    query = db.get(Drawing, job.query_drawing_id) if job else None
    candidate = db.get(Drawing, match.candidate_drawing_id)
    if query is None or candidate is None:
        raise ValueError("match result references missing drawings")

    query_views = {view.view_idx: view for view in (query.views or [])}
    candidate_views = {view.view_idx: view for view in (candidate.views or [])}

    overlay_blocks: list[str] = []
    rows_html: list[str] = []
    for pair in match.view_pairs or []:
        q_row = query_views.get(pair.get("q_idx"))
        c_row = candidate_views.get(pair.get("c_idx"))
        if q_row is None or c_row is None:
            continue
        q_mask = (q_row.data or {}).get("mask_png")
        c_mask = (c_row.data or {}).get("mask_png")
        img_html = ""
        if q_mask and c_mask:
            b64 = _overlay_png_b64(q_mask, c_mask)
            img_html = (
                f'<img class="overlay" alt="view overlay" '
                f'src="data:image/png;base64,{b64}" />'
            )
        overlay_blocks.append(
            '<div class="pair">'
            f"<h4>查询视图 {pair.get('q_idx')} ↔ 候选视图 {pair.get('c_idx')}</h4>"
            f'<div class="pair-meta">相似度 {pair.get("similarity"):.3f} · '
            f'尺度比 k={pair.get("scale_ratio"):.3f}</div>'
            f"{img_html}</div>"
        )
        rows_html.append(
            f"<tr><td>{pair.get('q_idx')}</td><td>{pair.get('c_idx')}</td>"
            f"<td>{pair.get('similarity'):.3f}</td><td>{pair.get('scale_ratio'):.3f}</td></tr>"
        )

    reviews = db.scalars(
        select(Feedback)
        .where(Feedback.match_result_id == match.id)
        .order_by(Feedback.created_at.desc())
    ).all()
    review_html = ""
    if reviews:
        review_html = "<h3>复核记录</h3><ul>" + "".join(
            f"<li>{html.escape(item.label)} · {html.escape(item.reason or '')}</li>"
            for item in reviews
        ) + "</ul>"

    class_label, class_color = _CLASS_LABELS.get(match.score_class, (match.score_class, "#555"))
    def_name = lambda d: html.escape(d.title or d.file_no or f"Drawing #{d.id}")
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    report = f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"/>
<title>图纸查重差异报告 #{match.id}</title>
<style>
  body {{ font-family: -apple-system, "Segoe UI", "Microsoft YaHei", sans-serif; margin: 24px; color: #1f1f1f; }}
  h1 {{ font-size: 22px; margin-bottom: 4px; }}
  .sub {{ color: #888; font-size: 13px; margin-bottom: 18px; }}
  .badge {{ display: inline-block; padding: 2px 10px; border-radius: 12px; color: #fff; font-size: 13px; }}
  table {{ border-collapse: collapse; margin: 10px 0 18px; width: 100%; max-width: 860px; }}
  th, td {{ border: 1px solid #e5e5e5; padding: 6px 10px; font-size: 13px; text-align: left; }}
  th {{ background: #fafafa; }}
  .pair {{ display: inline-block; vertical-align: top; margin: 0 18px 18px 0; }}
  .pair h4 {{ font-size: 13px; margin: 4px 0; }}
  .pair-meta {{ font-size: 12px; color: #777; margin-bottom: 6px; }}
  .overlay {{ width: 288px; image-rendering: pixelated; border: 1px solid #eee; border-radius: 4px; }}
  .legend span {{ margin-right: 14px; font-size: 12px; }}
  .dot {{ display: inline-block; width: 10px; height: 10px; border-radius: 2px; margin-right: 4px; }}
  @media print {{ body {{ margin: 8px; }} }}
</style></head>
<body>
  <h1>CAD 图纸查重差异报告</h1>
  <div class="sub">报告编号 #{match.id} · 生成时间 {now} · 系统仅推荐，复用需人工确认</div>
  <p><span class="badge" style="background:{class_color}">{html.escape(class_label)}</span>
     &nbsp; 相似度 <b>{match.score:.3f}</b>
     &nbsp; 尺度比 k = <b>{'—' if match.scale_k is None else f'{match.scale_k:.3f}'}</b>
     &nbsp; 匹配视图 <b>{match.matched_views}</b> 对</p>
  <table>
    <tr><th>查询图纸</th><td>{def_name(query)}（#{query.id}）</td></tr>
    <tr><th>候选图纸</th><td>{def_name(candidate)}（#{candidate.id}）</td></tr>
    <tr><th>材料 / 板厚</th><td>{html.escape(candidate.material or '—')} / {candidate.thickness if candidate.thickness is not None else '—'} mm</td></tr>
    <tr><th>判定理由</th><td>{html.escape(match.reason or '')}</td></tr>
  </table>
  <div class="legend">
    <span><i class="dot" style="background:#1677ff"></i>仅查询图</span>
    <span><i class="dot" style="background:#fa541c"></i>仅候选图</span>
    <span><i class="dot" style="background:#141414"></i>重合</span>
  </div>
  <h3>视图配对</h3>
  <table><tr><th>查询视图</th><th>候选视图</th><th>相似度</th><th>尺度比 k</th></tr>
  {''.join(rows_html) or '<tr><td colspan="4">无匹配视图</td></tr>'}
  </table>
  <h3>叠加高亮</h3>
  {''.join(overlay_blocks) or '<p>无可视化叠加</p>'}
  {review_html}
  <hr/>
  <p class="sub">本报告由 CAD 图纸查重平台自动生成；k = 候选图尺寸 / 查询图尺寸；A/B/C/D 阈值可配置。</p>
</body></html>"""
    storage.save_bytes(key, report.encode("utf-8"))
    return report
