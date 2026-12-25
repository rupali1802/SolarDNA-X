"""
The telemetry ingestion pipeline (§25). Every reading -- whether it
arrived via REST or MQTT -- goes through the exact same path:

  1. store raw reading (never lost, never overwritten, §14)
  2. validate
  3. process (feature engineering) if valid
  4. update the panel's Energy DNA snapshot
  5. run predictions (health/fault/RUL) if processing succeeded
  6. check alert rules
  7. generate a maintenance recommendation if warranted
  8. return a result the caller can broadcast over WebSocket (§48)
"""
from datetime import datetime, timezone
from typing import Optional, List

from sqlalchemy.orm import Session

from app.models.panel import SolarPanel
from app.models.telemetry import SensorReading, ProcessedReading, DataSource
from app.models.energy_dna import EnergyDNA
from app.schemas.telemetry import TelemetryIn, TelemetryIngestResult
from app.ml.preprocessing import validate_reading, compute_power, detect_outlier_zscore
from app.ml.feature_engineering import build_feature_row
from app.core.config import settings


class UnknownPanelError(Exception):
    pass


def _age_years(installation_date, ts: datetime) -> float:
    if not installation_date:
        return 0.0
    delta_days = (ts.date() - installation_date).days
    return max(delta_days, 0) / 365.0


def _recent_power_avg(db: Session, panel_id: int, exclude_reading_id: int, window: int = 5) -> Optional[float]:
    rows = (
        db.query(SensorReading.power)
        .filter(SensorReading.panel_id == panel_id, SensorReading.id != exclude_reading_id,
                SensorReading.power.isnot(None))
        .order_by(SensorReading.timestamp.desc())
        .limit(window)
        .all()
    )
    vals = [r[0] for r in rows if r[0] is not None]
    return (sum(vals) / len(vals)) if vals else None


def ingest_reading(db: Session, payload: TelemetryIn) -> TelemetryIngestResult:
    panel = db.query(SolarPanel).filter(SolarPanel.energy_dna_id == payload.panel_id).first()
    if panel is None:
        raise UnknownPanelError(f"Unknown panel_id '{payload.panel_id}' -- register the panel first (§7)")

    ts = payload.timestamp or datetime.now(timezone.utc)
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)

    power = compute_power(payload.voltage, payload.current, payload.power)  # §4: never blindly trust incoming power

    validation = validate_reading(
        payload.voltage, payload.current, payload.temperature, payload.irradiance, payload.humidity,
    )

    reading = SensorReading(
        panel_id=panel.id, timestamp=ts,
        voltage=payload.voltage, current=payload.current, power=power,
        temperature=payload.temperature, irradiance=payload.irradiance, humidity=payload.humidity,
        source=DataSource(payload.source),
    )
    db.add(reading)
    db.flush()  # get reading.id

    recent_powers = [
        r[0] for r in db.query(SensorReading.power)
        .filter(SensorReading.panel_id == panel.id, SensorReading.id != reading.id)
        .order_by(SensorReading.timestamp.desc()).limit(20).all()
    ]
    is_outlier = detect_outlier_zscore(power, recent_powers)

    feat = None
    processed = None
    if validation.is_valid:
        age_years = _age_years(panel.installation_date, ts)
        recent_avg = _recent_power_avg(db, panel.id, reading.id)
        feat = build_feature_row(
            voltage=payload.voltage, current=payload.current, power=power,
            temperature=payload.temperature, irradiance=payload.irradiance,
            rated_power=panel.rated_power, age_years=age_years, power_rolling_avg=recent_avg,
        )
        processed = ProcessedReading(
            raw_reading_id=reading.id, panel_id=panel.id, timestamp=ts,
            voltage=payload.voltage, current=payload.current, power=power,
            temperature=payload.temperature, irradiance=payload.irradiance,
            efficiency=feat["efficiency"], power_rolling_avg=feat["power_rolling_avg"],
            temp_deviation=feat["temp_deviation"], is_outlier=is_outlier, was_imputed=False,
        )
        db.add(processed)

    dna = panel.energy_dna
    if dna is None:
        dna = EnergyDNA(panel_id=panel.id)
        db.add(dna)

    previous_power = dna.last_power if dna.last_power is not None else (recent_powers[0] if recent_powers else None)

    dna.last_voltage = payload.voltage
    dna.last_current = payload.current
    dna.last_power = power
    dna.last_temperature = payload.temperature
    dna.last_irradiance = payload.irradiance
    if feat is not None:
        dna.last_efficiency = feat["efficiency"]
    dna.last_reading_at = ts
    dna.last_data_source = payload.source
    if panel.installation_date:
        dna.age_days = (ts.date() - panel.installation_date).days

    prediction_triggered = False
    alerts_created: List[str] = []
    maintenance_generated = False

    if feat is not None and settings.PREDICTION_ON_EVERY_READING:
        from app.services.prediction_service import run_all_predictions
        health_pred, fault_pred, rul_pred = run_all_predictions(db, panel, feat)
        prediction_triggered = True

        if health_pred:
            dna.health_score = health_pred.health_score
            dna.health_category = health_pred.health_category
        if fault_pred:
            dna.fault_class = fault_pred.fault_class
            dna.fault_probability = fault_pred.probability
            if fault_pred.fault_class != "Normal":
                dna.fault_count = (dna.fault_count or 0) + 1
        if rul_pred:
            dna.rul_years = rul_pred.rul_years
            dna.rul_is_prototype = rul_pred.is_prototype
        dna.prediction_timestamp = datetime.now(timezone.utc)
        if health_pred:
            dna.model_version = health_pred.model_version

        from app.services.alert_service import evaluate_alerts
        alerts_created = evaluate_alerts(db, panel, reading, health_pred, fault_pred, previous_power=previous_power)

        from app.services.maintenance_service import maybe_generate_recommendation
        record = maybe_generate_recommendation(db, panel, fault_pred, health_pred, reading)
        maintenance_generated = record is not None
        if maintenance_generated:
            dna.maintenance_count = (dna.maintenance_count or 0) + 1

    db.commit()
    db.refresh(reading)

    return TelemetryIngestResult(
        reading_id=reading.id,
        validated=validation.is_valid,
        validation_issues=validation.issues,
        processed=processed is not None,
        prediction_triggered=prediction_triggered,
        alerts_created=alerts_created,
        maintenance_generated=maintenance_generated,
    )
