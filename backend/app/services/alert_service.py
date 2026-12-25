"""
Rule-based alert evaluation (§39). Every alert is generated directly from
a measured value or a real model prediction -- never fabricated.
"""
from datetime import datetime, timezone, timedelta
from typing import List, Optional

from sqlalchemy.orm import Session

from app.models.panel import SolarPanel, PanelStatus
from app.models.telemetry import SensorReading
from app.models.alert import Alert, AlertType, AlertLevel
from app.models.prediction import HealthPrediction, FaultPrediction
from app.core.config import settings
from app.services.sms_service import dispatch_sms_for_alert


def format_alert_message(alert: Alert) -> str:
    if not alert.panel:
        return alert.message

    identity_markers = (
        ": predicted fault ",
        " health score dropped ",
        " temperature reached ",
        " voltage ",
        " current ",
        " power dropped ",
        " has not reported data ",
    )
    for marker in identity_markers:
        marker_index = alert.message.find(marker)
        if marker_index >= 0:
            return f"{alert.panel.name}{alert.message[marker_index:]}"
    return alert.message


def _create_alert(db: Session, panel: SolarPanel, alert_type: AlertType, level: AlertLevel, message: str) -> Alert:
    alert = Alert(panel_id=panel.id, alert_type=alert_type, level=level, message=message)
    db.add(alert)
    db.flush()
    dispatch_sms_for_alert(db, panel, alert)
    return alert


def evaluate_alerts(db: Session, panel: SolarPanel, reading: SensorReading,
                     health_pred: Optional[HealthPrediction],
                     fault_pred: Optional[FaultPrediction],
                     previous_power: Optional[float] = None) -> List[str]:
    created: List[str] = []

    if health_pred and health_pred.health_category == "Critical":
        _create_alert(db, panel, AlertType.CRITICAL_HEALTH, AlertLevel.CRITICAL,
                       f"{panel.name} health score dropped to {health_pred.health_score:.1f} (Critical)")
        created.append(AlertType.CRITICAL_HEALTH.value)

    if reading.temperature is not None and reading.temperature > settings.TEMP_HIGH_THRESHOLD_C:
        _create_alert(db, panel, AlertType.HIGH_TEMPERATURE, AlertLevel.WARNING,
                       f"{panel.name} temperature reached {reading.temperature:.1f}C "
                       f"(threshold {settings.TEMP_HIGH_THRESHOLD_C}C)")
        created.append(AlertType.HIGH_TEMPERATURE.value)

    if (reading.voltage is not None and reading.voltage > 0
            and not (settings.VOLTAGE_MIN_V <= reading.voltage <= settings.VOLTAGE_MAX_V)):
        _create_alert(db, panel, AlertType.ABNORMAL_VOLTAGE, AlertLevel.WARNING,
                       f"{panel.name} voltage {reading.voltage:.1f}V outside expected range "
                       f"[{settings.VOLTAGE_MIN_V},{settings.VOLTAGE_MAX_V}]V")
        created.append(AlertType.ABNORMAL_VOLTAGE.value)

    if reading.current is not None and reading.current > settings.CURRENT_MAX_A:
        _create_alert(db, panel, AlertType.ABNORMAL_CURRENT, AlertLevel.WARNING,
                       f"{panel.name} current {reading.current:.1f}A exceeded {settings.CURRENT_MAX_A}A")
        created.append(AlertType.ABNORMAL_CURRENT.value)

    dna = panel.energy_dna
    prev_p = previous_power if previous_power is not None else (dna.last_power if dna else None)
    if prev_p and reading.power is not None and prev_p > 0:
        drop_pct = 100.0 * (prev_p - reading.power) / prev_p
        if drop_pct >= settings.POWER_DROP_PCT_ALERT and (reading.irradiance or 0) > 300:
            _create_alert(db, panel, AlertType.POWER_DROP, AlertLevel.WARNING,
                           f"{panel.name} power dropped {drop_pct:.0f}% versus the previous reading")
            created.append(AlertType.POWER_DROP.value)

    if fault_pred and fault_pred.fault_class != "Normal" and fault_pred.probability >= 0.5:
        level = AlertLevel.CRITICAL if fault_pred.severity == "HIGH" else AlertLevel.WARNING
        _create_alert(db, panel, AlertType.FAULT_PREDICTED, level,
                       f"{panel.name}: predicted fault '{fault_pred.fault_class}' "
                       f"(confidence {fault_pred.probability * 100:.0f}%)")
        created.append(AlertType.FAULT_PREDICTED.value)

    return created


def check_sensor_offline(db: Session) -> List[str]:
    """Scans all ACTIVE panels for stale data (§40). Call from a periodic
    task or a lightweight polling endpoint -- not triggered per-reading."""
    threshold = datetime.now(timezone.utc) - timedelta(minutes=settings.SENSOR_OFFLINE_MINUTES)
    created: List[str] = []
    panels = db.query(SolarPanel).filter(SolarPanel.status == PanelStatus.ACTIVE).all()

    for panel in panels:
        dna = panel.energy_dna
        if not dna or not dna.last_reading_at:
            continue
        last_seen = dna.last_reading_at
        if last_seen.tzinfo is None:
            last_seen = last_seen.replace(tzinfo=timezone.utc)
        if last_seen >= threshold:
            continue

        already_alerted = (
            db.query(Alert)
            .filter(Alert.panel_id == panel.id, Alert.alert_type == AlertType.SENSOR_OFFLINE,
                    Alert.created_at >= threshold)
            .first()
        )
        if already_alerted:
            continue

        _create_alert(db, panel, AlertType.SENSOR_OFFLINE, AlertLevel.WARNING,
                       f"{panel.name} has not reported data for over {settings.SENSOR_OFFLINE_MINUTES} minutes")
        created.append(f"{panel.energy_dna_id}:SENSOR_OFFLINE")

    if created:
        db.commit()
    return created
