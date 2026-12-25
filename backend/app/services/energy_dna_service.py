"""
Energy DNA reads (§16, §34). The snapshot itself is updated -- never
overwritten wholesale -- by telemetry_service on every ingested reading;
this module reads it back and assembles the lifecycle timeline.
"""
from typing import Optional, List
from sqlalchemy.orm import Session

from app.models.panel import SolarPanel
from app.models.energy_dna import EnergyDNA
from app.models.prediction import FaultPrediction
from app.models.maintenance import MaintenanceRecord
from app.schemas.energy_dna import TimelineEvent


def get_energy_dna(panel: SolarPanel) -> Optional[EnergyDNA]:
    return panel.energy_dna


def build_timeline(db: Session, panel: SolarPanel, limit: int = 200) -> List[TimelineEvent]:
    events: List[TimelineEvent] = []

    events.append(TimelineEvent(
        event_type="INSTALLATION", timestamp=panel.created_at,
        title="Panel registered", detail=f"Serial {panel.serial_number}, rated {panel.rated_power}W",
    ))

    faults = (
        db.query(FaultPrediction)
        .filter(FaultPrediction.panel_id == panel.id, FaultPrediction.fault_class != "Normal")
        .order_by(FaultPrediction.created_at.desc()).limit(limit).all()
    )
    for f in faults:
        events.append(TimelineEvent(
            event_type="FAULT", timestamp=f.created_at, title=f"Fault predicted: {f.fault_class}",
            detail=f"Confidence {f.probability * 100:.0f}%, severity {f.severity}", severity=f.severity,
        ))

    records = (
        db.query(MaintenanceRecord)
        .filter(MaintenanceRecord.panel_id == panel.id)
        .order_by(MaintenanceRecord.generated_at.desc()).limit(limit).all()
    )
    for m in records:
        status = m.status.value if hasattr(m.status, "value") else str(m.status)
        priority = m.priority.value if hasattr(m.priority, "value") else str(m.priority)
        events.append(TimelineEvent(
            event_type="MAINTENANCE", timestamp=m.generated_at, title=m.issue,
            detail=f"{m.recommendation} (status: {status})", severity=priority,
        ))

    events.sort(key=lambda e: e.timestamp, reverse=True)
    return events[:limit]
