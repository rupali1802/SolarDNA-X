"""
Maintenance records: list, manual creation, status updates (§37).
"""
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.user import User
from app.models.maintenance import MaintenanceRecord, MaintenanceStatus
from app.models.panel import SolarPanel
from app.schemas.maintenance import MaintenanceCreate, MaintenanceUpdate, MaintenanceOut
from app.api.deps import require_operator_or_admin
from app.services import maintenance_service

router = APIRouter(prefix="/maintenance", tags=["maintenance"])


def _to_out(record: MaintenanceRecord) -> MaintenanceOut:
    panel = record.panel
    return MaintenanceOut(
        id=record.id, panel_id=record.panel_id,
        panel_name=panel.name if panel else None, energy_dna_id=panel.energy_dna_id if panel else None,
        issue=record.issue, recommendation=record.recommendation, reason=record.reason,
        priority=record.priority.value, status=record.status.value, technician=record.technician,
        auto_generated=record.auto_generated, generated_at=record.generated_at, resolved_at=record.resolved_at,
    )


@router.get("", response_model=List[MaintenanceOut])
def list_maintenance(panel_id: Optional[int] = None,
                      status_filter: Optional[str] = Query(default=None, alias="status"),
                      db: Session = Depends(get_db), _user: User = Depends(require_operator_or_admin)):
    query = db.query(MaintenanceRecord)
    if panel_id:
        query = query.filter(MaintenanceRecord.panel_id == panel_id)
    if status_filter:
        query = query.filter(MaintenanceRecord.status == MaintenanceStatus(status_filter))
    records = query.order_by(MaintenanceRecord.generated_at.desc()).limit(500).all()
    return [_to_out(r) for r in records]


@router.post("", response_model=MaintenanceOut, status_code=201)
def create_maintenance(payload: MaintenanceCreate, db: Session = Depends(get_db),
                        _user: User = Depends(require_operator_or_admin)):
    if not db.query(SolarPanel).filter(SolarPanel.id == payload.panel_id).first():
        raise HTTPException(status_code=404, detail="Panel not found")
    record = maintenance_service.create_manual_record(db, payload)
    return _to_out(record)


@router.patch("/{record_id}", response_model=MaintenanceOut)
def update_maintenance(record_id: int, payload: MaintenanceUpdate, db: Session = Depends(get_db),
                        _user: User = Depends(require_operator_or_admin)):
    record = db.query(MaintenanceRecord).filter(MaintenanceRecord.id == record_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Maintenance record not found")
    record = maintenance_service.update_record(db, record, payload)
    return _to_out(record)
