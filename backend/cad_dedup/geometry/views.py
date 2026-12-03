# -*- coding: utf-8 -*-
"""Split annotation-stripped geometry into views (connected components)."""
from __future__ import annotations

import collections

from .. import config
from ..types import BBox, Circle, Segment, View
from ..ingest.dxf_loader import geometry_bbox


class _UnionFind:
    def __init__(self, n: int) -> None:
        self.parent = list(range(n))
        self.rank = [0] * n

    def find(self, x: int) -> int:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: int, b: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return
        if self.rank[ra] < self.rank[rb]:
            ra, rb = rb, ra
        self.parent[rb] = ra
        if self.rank[ra] == self.rank[rb]:
            self.rank[ra] += 1


def _bbox_of(segments: list[Segment], circles: list[Circle]) -> BBox | None:
    return geometry_bbox(segments, circles)


def build_views(
    segments: list[Segment],
    circles: list[Circle],
    bend_segments: list[Segment],
) -> list[View]:
    """Group primitives into views and return them in reading order."""
    sheet_bbox = _bbox_of(segments, circles)
    if sheet_bbox is None or sheet_bbox.diag <= 0:
        return []
    diag = sheet_bbox.diag
    tol = max(config.VIEW_ENDPOINT_TOL_RATIO * diag, config.VIEW_ENDPOINT_TOL_MIN_MM)

    # --- union-find over segments sharing an endpoint (with tolerance) -------
    uf = _UnionFind(len(segments))
    grid: dict[tuple[int, int], int] = {}
    for idx, seg in enumerate(segments):
        for x, y in ((seg.x1, seg.y1), (seg.x2, seg.y2)):
            key = (round(x / tol), round(y / tol))
            if key in grid:
                uf.union(idx, grid[key])
            else:
                grid[key] = idx

    groups: dict[int, list[int]] = collections.defaultdict(list)
    for idx in range(len(segments)):
        groups[uf.find(idx)].append(idx)

    components: list[dict] = []
    for seg_ids in groups.values():
        segs = [segments[i] for i in seg_ids]
        bbox = _bbox_of(segs, [])
        if bbox is None:
            continue
        components.append({"segments": segs, "circles": [], "bends": [], "bbox": bbox})

    # --- drop tiny components before holes are attached ---------------------
    min_comp_diag = config.VIEW_MIN_COMPONENT_DIAG_RATIO * diag
    components = [c for c in components if c["bbox"].diag >= min_comp_diag]
    sheet_area = max(sheet_bbox.area, 1e-9)
    components = [
        c for c in components
        if not _is_spurious(c["bbox"], sheet_area, len(c["segments"]), len(c["circles"]))
    ]

    # --- attach circles and bend lines to the smallest containing component -
    circle_comp_boxes: list[dict] = []
    for circle in circles:
        bbox = BBox(circle.cx - circle.r, circle.cy - circle.r, circle.cx + circle.r, circle.cy + circle.r)
        circle_comp_boxes.append({"segments": [], "circles": [circle], "bends": [], "bbox": bbox})
    for bend in bend_segments:
        bbox = BBox(
            min(bend.x1, bend.x2), min(bend.y1, bend.y2),
            max(bend.x1, bend.x2), max(bend.y1, bend.y2),
        )
        # bend lines are attached to the view whose bbox contains their midpoint
        best_idx, best_area = None, None
        for i, comp in enumerate(components):
            if comp["bbox"].contains_point(*bbox.center, margin=1e-6):
                if best_area is None or comp["bbox"].area < best_area:
                    best_idx, best_area = i, comp["bbox"].area
        if best_idx is not None:
            components[best_idx]["bends"].append(bend)
        else:
            components.append({"segments": [], "circles": [], "bends": [bend], "bbox": bbox})

    for circ_comp in circle_comp_boxes:
        best_idx, best_area = None, None
        for i, comp in enumerate(components):
            if comp["bbox"].contains_point(*circ_comp["bbox"].center, margin=1e-6):
                if best_area is None or comp["bbox"].area < best_area:
                    best_idx, best_area = i, comp["bbox"].area
        if best_idx is not None:
            components[best_idx]["circles"].extend(circ_comp["circles"])
        else:
            components.append(circ_comp)

    # --- merge heavily overlapping components into views --------------------
    components.sort(key=lambda c: c["bbox"].area, reverse=True)
    clusters: list[dict] = []
    for comp in components:
        best_cluster = None
        best_ratio = 0.0
        for cluster in clusters:
            inter = comp["bbox"].intersection_area(cluster["bbox"])
            ratio = inter / comp["bbox"].area if comp["bbox"].area > 0 else 0.0
            if ratio > best_ratio:
                best_cluster, best_ratio = cluster, ratio
        if best_cluster is not None and best_ratio >= config.VIEW_CLUSTER_OVERLAP_RATIO:
            best_cluster["segments"].extend(comp["segments"])
            best_cluster["circles"].extend(comp["circles"])
            best_cluster["bends"].extend(comp["bends"])
            best_cluster["bbox"] = _union_bbox(best_cluster["bbox"], comp["bbox"])
        else:
            clusters.append(
                {
                    "segments": list(comp["segments"]),
                    "circles": list(comp["circles"]),
                    "bends": list(comp["bends"]),
                    "bbox": comp["bbox"],
                }
            )

    # --- finalize views -----------------------------------------------------
    min_view_diag = config.VIEW_MIN_VIEW_DIAG_RATIO * diag
    views: list[View] = []
    for cluster in clusters:
        bbox = _bbox_of(cluster["segments"], cluster["circles"]) or cluster["bbox"]
        if bbox.diag < min_view_diag:
            continue
        if len(cluster["segments"]) + len(cluster["circles"]) < 2:
            continue
        if _is_spurious(bbox, sheet_area, len(cluster["segments"]), len(cluster["circles"])):
            continue
        views.append(
            View(
                idx=0,
                segments=cluster["segments"],
                circles=cluster["circles"],
                bend_segments=cluster["bends"],
                bbox=bbox,
            )
        )

    # reading order: top row first, then left-to-right
    views.sort(key=lambda v: (-round(v.bbox.y1, 3), round(v.bbox.x0, 3)))
    for i, view in enumerate(views):
        view.idx = i
    return views


def _is_spurious(bbox: BBox, sheet_area: float, n_segments: int, n_circles: int) -> bool:
    """Filter thin line strips / leader leftovers that are not real views.

    A view must be reasonably compact. Very thin, elongated, tiny, feature-free
    components are usually dimension/leader/table leftovers on a geometry layer.
    """
    if sheet_area <= 0 or bbox.width <= 0 or bbox.height <= 0:
        return True
    area_ratio = bbox.area / sheet_area
    aspect = max(bbox.width, bbox.height) / min(bbox.width, bbox.height)
    return area_ratio < 0.03 and aspect > 8.0 and n_segments <= 6 and n_circles == 0


def _union_bbox(a: BBox, b: BBox) -> BBox:
    return BBox(min(a.x0, b.x0), min(a.y0, b.y0), max(a.x1, b.x1), max(a.y1, b.y1))
