"""
Runs the ACTUAL trained models (app.ml.model_loader) against a single
feature row, explains the prediction (app.ml.xai), and persists both.
If a model isn't available (not yet trained), returns None for that
prediction instead of fabricating one -- see §17/§18/§19/§66.
"""
from typing import Optional, Tuple, Dict, List

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from app.models.panel import SolarPanel
from app.models.prediction import HealthPrediction, FaultPrediction, RULPrediction
from app.ml.model_loader import get_registry
from app.ml.xai import explain_prediction
from app.core.config import settings


def _health_category(score: float) -> str:
    if score >= settings.HEALTH_EXCELLENT_MIN:
        return "Excellent"
    if score >= settings.HEALTH_GOOD_MIN:
        return "Good"
    if score >= settings.HEALTH_WARNING_MIN:
        return "Warning"
    return "Critical"


def _severity_for_fault(fault_class: str, probability: float) -> str:
    if fault_class == "Normal":
        return "NONE"
    if probability >= 0.75:
        return "HIGH"
    if probability >= 0.50:
        return "MEDIUM"
    return "LOW"


def _as_df(feat: Dict[str, float], feature_order: List[str]) -> pd.DataFrame:
    return pd.DataFrame([[feat[f] for f in feature_order]], columns=feature_order)


_FAULT_PENALTIES = {
    "Normal": 0.0,
    "Shading": 15.0,
    "Degradation": 25.0,
    "Open Circuit": 50.0,
    "Short Circuit": 60.0,
}


def _calculate_formula_health(
    feat: Dict[str, float], fault_pred: Optional[FaultPrediction] = None
) -> Tuple[float, Dict]:
    """
    Transparent, physics-based Calculated Health Index (0-100) derived from
    measured efficiency ratio, NOCT thermal deviation, and detected fault state.
    Used when no ground-truth ML health regressor is available.
    """
    irradiance = float(feat.get("irradiance", 0.0))
    efficiency = float(feat.get("efficiency", 0.0))
    temp_dev = float(feat.get("temp_deviation", 0.0))

    if irradiance >= 50.0:
        eff_score = float(np.clip(efficiency * 100.0, 0.0, 100.0))
    else:
        eff_score = 90.0  # neutral baseline during night / near-zero irradiance

    thermal_penalty = min(20.0, max(0.0, temp_dev) * 0.5)
    fault_name = fault_pred.fault_class if fault_pred else "Normal"
    fault_penalty = _FAULT_PENALTIES.get(fault_name, 10.0)

    score = float(np.clip(eff_score - thermal_penalty - fault_penalty, 0.0, 100.0))
    explanation = {
        "method": "formula",
        "top_factors": [
            {
                "feature": "efficiency",
                "value": round(efficiency, 3),
                "impact": round(eff_score, 4),
                "direction": "positive",
            },
            {
                "feature": "temp_deviation",
                "value": round(temp_dev, 3),
                "impact": round(-thermal_penalty, 4),
                "direction": "negative" if thermal_penalty > 0 else "positive",
            },
            {
                "feature": "irradiance",
                "value": round(irradiance, 3),
                "impact": round(-fault_penalty, 4),
                "direction": "negative" if fault_penalty > 0 else "positive",
            },
        ],
    }
    return round(score, 2), explanation


def run_health_prediction(
    db: Session,
    panel: SolarPanel,
    feat: Dict[str, float],
    fault_pred: Optional[FaultPrediction] = None,
) -> Optional[HealthPrediction]:
    lm = get_registry().health
    if lm.available:
        x_df = _as_df(feat, lm.features)
        score = float(np.clip(lm.model.predict(x_df)[0], 0, 100))
        background = lm.background if lm.background is not None else x_df.to_numpy()
        explanation = explain_prediction(lm.model, lm.features, x_df.to_numpy(), background)
        version = lm.version
    else:
        score, explanation = _calculate_formula_health(feat, fault_pred=fault_pred)
        version = "formula-v1.0"

    pred = HealthPrediction(
        panel_id=panel.id, health_score=round(score, 2), health_category=_health_category(score),
        model_version=version, xai_explanation=explanation,
    )
    db.add(pred)
    db.flush()
    return pred


def run_fault_prediction(db: Session, panel: SolarPanel, feat: Dict[str, float]) -> Optional[FaultPrediction]:
    lm = get_registry().fault
    if not lm.available or lm.label_encoder is None:
        return None
    x_df = _as_df(feat, lm.features)
    proba = lm.model.predict_proba(x_df)[0]
    class_idx = int(np.argmax(proba))
    fault_class = str(lm.label_encoder.inverse_transform([class_idx])[0])
    probability = float(proba[class_idx])
    background = lm.background if lm.background is not None else x_df.to_numpy()
    explanation = explain_prediction(
        lm.model, lm.features, x_df.to_numpy(), background, classifier_target_index=class_idx,
    )

    pred = FaultPrediction(
        panel_id=panel.id, fault_class=fault_class, probability=round(probability, 4),
        severity=_severity_for_fault(fault_class, probability),
        model_version=lm.version, xai_explanation=explanation,
    )
    db.add(pred)
    db.flush()
    return pred


def run_rul_prediction(db: Session, panel: SolarPanel, feat: Dict[str, float]) -> Optional[RULPrediction]:
    lm = get_registry().rul
    if not lm.available:
        return None
    x_df = _as_df(feat, lm.features)
    years = float(np.clip(lm.model.predict(x_df)[0], 0, None))
    note = lm.metadata.get("methodology_note", "Prototype RUL Estimation -- see model metadata.")

    pred = RULPrediction(
        panel_id=panel.id, rul_years=round(years, 2),
        is_prototype=bool(lm.metadata.get("is_prototype", True)),
        methodology_note=note, model_version=lm.version,
    )
    db.add(pred)
    db.flush()
    return pred


def run_all_predictions(
    db: Session, panel: SolarPanel, feat: Dict[str, float]
) -> Tuple[Optional[HealthPrediction], Optional[FaultPrediction], Optional[RULPrediction]]:
    fault_pred = run_fault_prediction(db, panel, feat)
    health_pred = run_health_prediction(db, panel, feat, fault_pred=fault_pred)
    rul_pred = run_rul_prediction(db, panel, feat)
    return (health_pred, fault_pred, rul_pred)
