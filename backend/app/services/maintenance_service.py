"""
Rule-based maintenance recommendation engine, layered on real measurements
and real model outputs (§23). Never invents a recommendation that isn't
tied to an actual predicted fault or health condition.
"""
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy.orm import Session

from app.models.panel import SolarPanel
from app.models.telemetry import SensorReading
from app.models.prediction import HealthPrediction, FaultPrediction
from app.models.maintenance import MaintenanceRecord, MaintenancePriority, MaintenanceStatus
from app.schemas.maintenance import MaintenanceCreate, MaintenanceUpdate
from app.core.config import settings

_RULES = {
    "Short Circuit": dict(
        issue="Short circuit fault detected on PV string",
        recommendation="Immediately isolate the panel/string and inspect wiring, junction box, and bypass diodes for short circuits.",
        priority=MaintenancePriority.CRITICAL,
    ),
    "Open Circuit": dict(
        issue="Open circuit fault detected on PV string",
        recommendation="Inspect DC connectors, cabling, fuses, and junction box solder joints for disconnects.",
        priority=MaintenancePriority.CRITICAL,
    ),
    "Shading": dict(
        issue="Partial shading or surface obstruction detected",
        recommendation="Inspect panel array for external shading obstructions, debris, or heavy localized soiling and clean if needed.",
        priority=MaintenancePriority.HIGH,
    ),
    "Degradation": dict(
        issue="PV module performance degradation detected",
        recommendation="Schedule a detailed IV-curve and thermal performance audit; evaluate cleaning vs. module replacement.",
        priority=MaintenancePriority.MEDIUM,
    ),
    "Low Power": dict(
        issue="Low power output at normal irradiance",
        recommendation="Inspect panel surface for soiling/shading and check wiring connections.",
        priority=MaintenancePriority.HIGH,
    ),
    "Overheating": dict(
        issue="Elevated operating temperature",
        recommendation="Inspect for poor ventilation, backsheet damage, or bypass diode failure.",
        priority=MaintenancePriority.HIGH,
    ),
    "Abnormal Voltage": dict(
        issue="Voltage outside expected range",
        recommendation="Perform electrical inspection of connectors, wiring, and bypass diodes.",
        priority=MaintenancePriority.CRITICAL,
    ),
    "Abnormal Current": dict(
        issue="Current outside expected range",
        recommendation="Perform electrical inspection for partial shorts or cell mismatch.",
        priority=MaintenancePriority.CRITICAL,
    ),
    "Performance Degradation": dict(
        issue="Accelerated long-term performance decline",
        recommendation="Schedule a detailed performance audit; evaluate repair vs. replacement.",
        priority=MaintenancePriority.MEDIUM,
    ),
}


def maybe_generate_recommendation(db: Session, panel: SolarPanel, fault_pred: Optional[FaultPrediction],
                                   health_pred: Optional[HealthPrediction],
                                   reading: SensorReading) -> Optional[MaintenanceRecord]:
    issue = recommendation = reason = None
    priority = None

    if fault_pred and fault_pred.fault_class in _RULES and fault_pred.probability >= 0.5:
        rule = _RULES[fault_pred.fault_class]
        issue, recommendation, priority = rule["issue"], rule["recommendation"], rule["priority"]
        reason = (f"Fault model predicted '{fault_pred.fault_class}' with "
                  f"{fault_pred.probability * 100:.0f}% confidence at {reading.timestamp}.")
    elif health_pred and health_pred.health_category == "Critical":
        issue = "Critical health score"
        recommendation = "Schedule a full repair/replacement assessment for this panel."
        priority = MaintenancePriority.CRITICAL
        reason = (f"Health score {health_pred.health_score:.1f} is below the critical "
                  f"threshold ({settings.HEALTH_WARNING_MIN}).")
    else:
        return None  # healthy panel -- continue normal monitoring, no ticket generated

    existing = (
        db.query(MaintenanceRecord)
        .filter(MaintenanceRecord.panel_id == panel.id, MaintenanceRecord.issue == issue,
                MaintenanceRecord.status.in_([MaintenanceStatus.OPEN, MaintenanceStatus.IN_PROGRESS]))
        .first()
    )
    if existing:
        return None  # don't spam duplicate open tickets for the same issue

    record = MaintenanceRecord(
        panel_id=panel.id, issue=issue, recommendation=recommendation, reason=reason,
        priority=priority, status=MaintenanceStatus.OPEN, auto_generated=True,
    )
    db.add(record)
    db.flush()
    return record


def create_manual_record(db: Session, data: MaintenanceCreate) -> MaintenanceRecord:
    record = MaintenanceRecord(
        panel_id=data.panel_id, issue=data.issue, recommendation=data.recommendation,
        reason=data.reason, priority=MaintenancePriority(data.priority),
        technician=data.technician, status=MaintenanceStatus.OPEN, auto_generated=False,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def update_record(db: Session, record: MaintenanceRecord, data: MaintenanceUpdate) -> MaintenanceRecord:
    if data.status is not None:
        record.status = MaintenanceStatus(data.status)
        if record.status == MaintenanceStatus.RESOLVED and record.resolved_at is None:
            record.resolved_at = datetime.now(timezone.utc)
    if data.technician is not None:
        record.technician = data.technician
    if data.priority is not None:
        record.priority = MaintenancePriority(data.priority)
    db.commit()
    db.refresh(record)
    return record
