"""
Latest AI predictions + explanations per panel (§36), plus model status
for the admin Model Management page (§57).
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.user import User
from app.models.prediction import HealthPrediction, FaultPrediction, RULPrediction
from app.schemas.prediction import HealthPredictionOut, FaultPredictionOut, RULPredictionOut, PredictionBundleOut
from app.api.deps import require_operator_or_admin
from app.services import panel_service
from app.ml.model_loader import get_registry

router = APIRouter(prefix="/predictions", tags=["predictions"])


def _latest(db: Session, model, panel_id: int):
    return db.query(model).filter(model.panel_id == panel_id).order_by(model.created_at.desc()).first()


def _dump(row) -> dict:
    return {c.name: getattr(row, c.name) for c in row.__table__.columns}


@router.get("/{energy_dna_id}", response_model=PredictionBundleOut)
def get_latest_predictions(energy_dna_id: str, db: Session = Depends(get_db),
                            _user: User = Depends(require_operator_or_admin)):
    panel = panel_service.get_panel_by_dna_id(db, energy_dna_id)
    if not panel:
        raise HTTPException(status_code=404, detail="Panel not found")

    health = _latest(db, HealthPrediction, panel.id)
    fault = _latest(db, FaultPrediction, panel.id)
    rul = _latest(db, RULPrediction, panel.id)

    return PredictionBundleOut(
        health=HealthPredictionOut(**_dump(health)) if health else None,
        fault=FaultPredictionOut(**_dump(fault)) if fault else None,
        rul=RULPredictionOut(**_dump(rul)) if rul else None,
    )


@router.get("/models/status")
def models_status(_user: User = Depends(require_operator_or_admin)):
    """Powers /admin/models (§57) -- real metadata from the trained artifacts, never invented."""
    return get_registry().status()
