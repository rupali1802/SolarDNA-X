"""
Panel CRUD + Energy DNA ID generation (§32, §54).
"""
from datetime import datetime, timezone
from typing import Optional, Tuple, List

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models.panel import SolarPanel, PanelStatus
from app.models.energy_dna import EnergyDNA
from app.schemas.panel import PanelCreate, PanelUpdate


def generate_energy_dna_id(db: Session) -> str:
    """Format: SDNA-{year}-{5-digit sequence}, e.g. SDNA-2026-00001 (§2)."""
    year = datetime.now(timezone.utc).year
    prefix = f"SDNA-{year}-"
    latest = (
        db.query(SolarPanel.energy_dna_id)
        .filter(SolarPanel.energy_dna_id.like(f"{prefix}%"))
        .order_by(SolarPanel.energy_dna_id.desc())
        .first()
    )
    next_seq = 1
    if latest:
        try:
            next_seq = int(latest[0].split("-")[-1]) + 1
        except (ValueError, IndexError):
            next_seq = 1
    return f"{prefix}{next_seq:05d}"


class DuplicatePanelError(Exception):
    pass


def create_panel(db: Session, data: PanelCreate) -> SolarPanel:
    if db.query(SolarPanel).filter(SolarPanel.serial_number == data.serial_number).first():
        raise DuplicatePanelError(f"serial_number '{data.serial_number}' is already registered")

    panel = SolarPanel(
        energy_dna_id=generate_energy_dna_id(db),
        serial_number=data.serial_number,
        name=data.name,
        manufacturer=data.manufacturer,
        model=data.model,
        panel_type=data.panel_type,
        rated_power=data.rated_power,
        installation_date=data.installation_date,
        location=data.location,
        latitude=data.latitude,
        longitude=data.longitude,
        orientation=data.orientation,
        tilt_angle=data.tilt_angle,
        expected_lifetime=data.expected_lifetime,
        status=PanelStatus.ACTIVE,
    )
    db.add(panel)
    db.flush()  # populate panel.id before creating the dependent Energy DNA row

    db.add(EnergyDNA(panel_id=panel.id, age_days=0, maintenance_count=0, fault_count=0, rul_is_prototype=True))
    db.commit()
    db.refresh(panel)
    return panel


def get_panel_by_id(db: Session, panel_id: int) -> Optional[SolarPanel]:
    return db.query(SolarPanel).filter(SolarPanel.id == panel_id).first()


def get_panel_by_dna_id(db: Session, energy_dna_id: str) -> Optional[SolarPanel]:
    return db.query(SolarPanel).filter(SolarPanel.energy_dna_id == energy_dna_id).first()


def update_panel(db: Session, panel: SolarPanel, data: PanelUpdate) -> SolarPanel:
    for field, value in data.model_dump(exclude_unset=True).items():
        if field == "status" and value is not None:
            panel.status = PanelStatus(value)
        else:
            setattr(panel, field, value)
    db.commit()
    db.refresh(panel)
    return panel


ALLOWED_SORT_FIELDS = {"name", "created_at", "rated_power", "status", "energy_dna_id"}


def list_panels(db: Session, search: Optional[str] = None, status: Optional[str] = None,
                 sort_by: str = "created_at", sort_dir: str = "desc",
                 page: int = 1, page_size: int = 20) -> Tuple[List[SolarPanel], int]:
    query = db.query(SolarPanel)
    if search:
        like = f"%{search}%"
        query = query.filter(or_(
            SolarPanel.name.ilike(like),
            SolarPanel.energy_dna_id.ilike(like),
            SolarPanel.serial_number.ilike(like),
            SolarPanel.location.ilike(like),
        ))
    if status:
        query = query.filter(SolarPanel.status == PanelStatus(status))

    total = query.count()

    sort_field = sort_by if sort_by in ALLOWED_SORT_FIELDS else "created_at"
    sort_col = getattr(SolarPanel, sort_field)
    sort_col = sort_col.desc() if sort_dir == "desc" else sort_col.asc()
    query = query.order_by(sort_col)

    page = max(page, 1)
    page_size = min(max(page_size, 1), 200)
    items = query.offset((page - 1) * page_size).limit(page_size).all()
    return items, total
