"""
GET /api/v1/energy-dna -- profile + lifecycle timeline (§34).
"""
from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.user import User
from app.models.panel import SolarPanel
from app.schemas.energy_dna import EnergyDNAOut, EnergyDNATimelineOut
from app.api.deps import require_operator_or_admin
from app.services import panel_service, energy_dna_service

router = APIRouter(prefix="/energy-dna", tags=["energy-dna"])


def _to_out(panel: SolarPanel) -> EnergyDNAOut:
    dna = panel.energy_dna
    return EnergyDNAOut(
        panel_id=panel.id, energy_dna_id=panel.energy_dna_id, serial_number=panel.serial_number,
        manufacturer=panel.manufacturer, model=panel.model, rated_power=panel.rated_power,
        installation_date=panel.installation_date.isoformat() if panel.installation_date else None,
        panel_type=panel.panel_type, orientation=panel.orientation, tilt_angle=panel.tilt_angle,
        last_voltage=dna.last_voltage if dna else None, last_current=dna.last_current if dna else None,
        last_power=dna.last_power if dna else None, last_temperature=dna.last_temperature if dna else None,
        last_irradiance=dna.last_irradiance if dna else None, last_efficiency=dna.last_efficiency if dna else None,
        last_reading_at=dna.last_reading_at if dna else None, last_data_source=dna.last_data_source if dna else None,
        age_days=dna.age_days if dna else None, maintenance_count=dna.maintenance_count if dna else 0,
        fault_count=dna.fault_count if dna else 0, performance_trend=dna.performance_trend if dna else None,
        degradation_trend_pct_per_year=dna.degradation_trend_pct_per_year if dna else None,
        health_score=dna.health_score if dna else None, health_category=dna.health_category if dna else None,
        fault_class=dna.fault_class if dna else None, fault_probability=dna.fault_probability if dna else None,
        rul_years=dna.rul_years if dna else None, rul_is_prototype=dna.rul_is_prototype if dna else True,
        prediction_timestamp=dna.prediction_timestamp if dna else None, model_version=dna.model_version if dna else None,
    )


@router.get("", response_model=List[EnergyDNAOut])
def list_energy_dna(db: Session = Depends(get_db), _user: User = Depends(require_operator_or_admin)):
    panels = db.query(SolarPanel).order_by(SolarPanel.created_at.desc()).all()
    return [_to_out(p) for p in panels]


@router.get("/{energy_dna_id}", response_model=EnergyDNAOut)
def get_energy_dna(energy_dna_id: str, db: Session = Depends(get_db), _user: User = Depends(require_operator_or_admin)):
    panel = panel_service.get_panel_by_dna_id(db, energy_dna_id)
    if not panel:
        raise HTTPException(status_code=404, detail="Panel not found")
    return _to_out(panel)


@router.get("/{energy_dna_id}/timeline", response_model=EnergyDNATimelineOut)
def get_timeline(energy_dna_id: str, db: Session = Depends(get_db), _user: User = Depends(require_operator_or_admin)):
    panel = panel_service.get_panel_by_dna_id(db, energy_dna_id)
    if not panel:
        raise HTTPException(status_code=404, detail="Panel not found")
    events = energy_dna_service.build_timeline(db, panel)
    return EnergyDNATimelineOut(panel_id=panel.id, energy_dna_id=panel.energy_dna_id, events=events)
