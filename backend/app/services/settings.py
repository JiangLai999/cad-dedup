# -*- coding: utf-8 -*-
"""Threshold / weight settings: persisted in DB and applied to the algorithm config."""
from __future__ import annotations

from sqlalchemy.orm import Session

import cad_dedup.config as algo_config
from app.models import AppSetting, User
from app.services.audit import log_audit

THRESHOLDS_KEY = "thresholds"
WEIGHTS_KEY = "weights"

THRESHOLD_DEFAULTS = {
    "class_a_min_score": algo_config.CLASS_A_MIN_SCORE,
    "class_c_min_score": algo_config.CLASS_C_MIN_SCORE,
    "class_b_max_scale_dev": algo_config.CLASS_B_MAX_SCALE_DEV,
    "scale_unity_tol": algo_config.SCALE_UNITY_TOL,
}
WEIGHT_DEFAULTS = {
    "view": dict(algo_config.VIEW_SIM_WEIGHTS),
    "drawing": dict(algo_config.DRAWING_SIM_WEIGHTS),
}


def _row(db: Session, key: str) -> AppSetting | None:
    return db.get(AppSetting, key)


def get_settings_payload(db: Session) -> dict:
    thresholds = dict(THRESHOLD_DEFAULTS)
    weights = {"view": dict(WEIGHT_DEFAULTS["view"]), "drawing": dict(WEIGHT_DEFAULTS["drawing"])}
    row = _row(db, THRESHOLDS_KEY)
    if row and isinstance(row.value, dict):
        thresholds.update({k: v for k, v in row.value.items() if k in THRESHOLD_DEFAULTS})
    row = _row(db, WEIGHTS_KEY)
    if row and isinstance(row.value, dict):
        for scope in ("view", "drawing"):
            weights[scope].update(row.value.get(scope, {}))
    return {"thresholds": thresholds, "weights": weights}


def _apply(thresholds: dict, weights: dict) -> None:
    algo_config.CLASS_A_MIN_SCORE = float(thresholds["class_a_min_score"])
    algo_config.CLASS_C_MIN_SCORE = float(thresholds["class_c_min_score"])
    algo_config.CLASS_B_MAX_SCALE_DEV = float(thresholds["class_b_max_scale_dev"])
    algo_config.SCALE_UNITY_TOL = float(thresholds["scale_unity_tol"])
    algo_config.VIEW_SIM_WEIGHTS.clear()
    algo_config.VIEW_SIM_WEIGHTS.update({k: float(v) for k, v in weights["view"].items()})
    algo_config.DRAWING_SIM_WEIGHTS.clear()
    algo_config.DRAWING_SIM_WEIGHTS.update({k: float(v) for k, v in weights["drawing"].items()})


def _validate(thresholds: dict, weights: dict) -> None:
    for key, value in thresholds.items():
        if not (0.0 <= float(value) <= 1.0):
            raise ValueError(f"{key} 必须在 [0,1] 范围内")
    for scope in ("view", "drawing"):
        for key, value in weights[scope].items():
            if float(value) < 0.0:
                raise ValueError(f"{scope}.{key} 必须为非负数")


def update_settings_payload(db: Session, payload: dict, *, actor: User | None, ip: str | None) -> dict:
    current = get_settings_payload(db)
    thresholds = current["thresholds"] | (payload.get("thresholds") or {})
    weights = {
        "view": current["weights"]["view"] | ((payload.get("weights") or {}).get("view") or {}),
        "drawing": current["weights"]["drawing"] | ((payload.get("weights") or {}).get("drawing") or {}),
    }
    thresholds = {k: float(v) for k, v in thresholds.items() if k in THRESHOLD_DEFAULTS}
    weights = {
        scope: {k: float(v) for k, v in weights[scope].items() if k in WEIGHT_DEFAULTS[scope]}
        for scope in ("view", "drawing")
    }
    _validate(thresholds, weights)
    _apply(thresholds, weights)

    changed: dict[str, str] = {}
    for key, value in ((THRESHOLDS_KEY, thresholds), (WEIGHTS_KEY, weights)):
        row = _row(db, key)
        if row is None:
            db.add(AppSetting(key=key, value=value, updated_by=actor.id if actor else None))
        else:
            row.value = value
            row.updated_by = actor.id if actor else None
        changed[key] = "updated"
    log_audit(
        db,
        action="settings.update",
        object_type="settings",
        payload={"thresholds": thresholds, "weights": weights},
        actor_id=actor.id if actor else None,
        ip=ip,
    )
    db.commit()
    return get_settings_payload(db)
