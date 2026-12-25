"""
Solar panel registration + CRUD + listing (§31, §32, §33).
"""
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.user import User
from app.models.panel import PanelStatus
from app.models.audit import AuditLog
from app.schemas.panel import PanelCreate, PanelUpdate, PanelOut, PanelListItem
from app.api.deps import require_admin, require_operator_or_admin
from app.services import panel_service

router = APIRouter(prefix="/panels", tags=["panels"])


@router.post("", response_model=PanelOut, status_code=status.HTTP_201_CREATED)
def register_panel(payload: PanelCreate, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    try:
        panel = panel_service.create_panel(db, payload)
    except panel_service.DuplicatePanelError as e:
        raise HTTPException(status_code=400, detail=str(e))
    db.add(AuditLog(user_id=admin.id, action="REGISTER_PANEL", object_type="solar_panel",
                     object_id=panel.energy_dna_id, details={"serial_number": panel.serial_number}))
    db.commit()
    return panel


@router.get("")
def list_panels(
    search: Optional[str] = None,
    status_filter: Optional[str] = Query(default=None, alias="status"),
    sort_by: str = "created_at", sort_dir: str = "desc",
    page: int = 1, page_size: int = 20,
    db: Session = Depends(get_db), _user: User = Depends(require_operator_or_admin),
):
    items, total = panel_service.list_panels(db, search, status_filter, sort_by, sort_dir, page, page_size)
    results = []
    for p in items:
        dna = p.energy_dna
        results.append(PanelListItem(
            id=p.id, energy_dna_id=p.energy_dna_id, name=p.name, location=p.location,
            last_power=dna.last_power if dna else None,
            health_score=dna.health_score if dna else None,
            health_category=dna.health_category if dna else None,
            status=p.status.value, last_reading_at=dna.last_reading_at if dna else None,
            last_data_source=dna.last_data_source if dna else None,
        ))
    return {"items": results, "total": total, "page": page, "page_size": page_size}


@router.get("/{energy_dna_id}", response_model=PanelOut)
def get_panel(energy_dna_id: str, db: Session = Depends(get_db), _user: User = Depends(require_operator_or_admin)):
    panel = panel_service.get_panel_by_dna_id(db, energy_dna_id)
    if not panel:
        raise HTTPException(status_code=404, detail="Panel not found")
    return panel


@router.patch("/{energy_dna_id}", response_model=PanelOut)
def edit_panel(energy_dna_id: str, payload: PanelUpdate, db: Session = Depends(get_db),
               admin: User = Depends(require_admin)):
    panel = panel_service.get_panel_by_dna_id(db, energy_dna_id)
    if not panel:
        raise HTTPException(status_code=404, detail="Panel not found")
    panel = panel_service.update_panel(db, panel, payload)
    db.add(AuditLog(user_id=admin.id, action="UPDATE_PANEL", object_type="solar_panel", object_id=energy_dna_id))
    db.commit()
    return panel


@router.patch("/{energy_dna_id}/deactivate", response_model=PanelOut)
def deactivate_panel(energy_dna_id: str, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    panel = panel_service.get_panel_by_dna_id(db, energy_dna_id)
    if not panel:
        raise HTTPException(status_code=404, detail="Panel not found")
    panel.status = PanelStatus.INACTIVE
    db.add(AuditLog(user_id=admin.id, action="DEACTIVATE_PANEL", object_type="solar_panel", object_id=energy_dna_id))
    db.commit()
    db.refresh(panel)
    return panel
