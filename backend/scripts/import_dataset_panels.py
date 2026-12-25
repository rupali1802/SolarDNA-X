"""Import ten held-out PV observations as dataset-backed panel records.

Run from the backend directory with:
    python scripts/import_dataset_panels.py

Each record keeps its source timestamp and DATASET provenance. It is not a
physical panel or live sensor feed. Predictions are generated without creating
operational alerts or maintenance work orders for historical observations.
"""
import random
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import settings
from app.core.database import SessionLocal
from app.ml.feature_engineering import build_feature_row
from app.ml.model_loader import get_registry
from app.models.energy_dna import EnergyDNA
from app.models.panel import PanelStatus, SolarPanel
from app.models.telemetry import SensorReading
from app.schemas.panel import PanelCreate
from app.schemas.telemetry import TelemetryIn
from app.services import panel_service, prediction_service, telemetry_service


DATASET_PATH = ROOT / "data" / "processed" / "pv_lifecycle_telemetry.csv"
FAULT_CLASSES = ("Normal", "Degradation", "Open Circuit", "Shading", "Short Circuit")
SAMPLES_PER_CLASS = 2
RANDOM_SEED = 42


def select_dataset_cases(dataset_path: Path) -> list[dict]:
    required = {
        "timestamp", "voltage", "current", "power", "temperature",
        "irradiance", "rated_power", "fault_class", "split",
    }
    frame = pd.read_csv(dataset_path)
    missing = required.difference(frame.columns)
    if missing:
        raise ValueError(f"Dataset is missing required columns: {', '.join(sorted(missing))}")

    test_rows = frame[frame["split"].astype(str).str.lower() == "test"]
    rng = random.Random(RANDOM_SEED)
    selected = []
    for fault_class in FAULT_CLASSES:
        candidates = test_rows[test_rows["fault_class"] == fault_class].to_dict("records")
        if len(candidates) < SAMPLES_PER_CLASS:
            raise ValueError(
                f"Expected at least {SAMPLES_PER_CLASS} test observations for {fault_class}; "
                f"found {len(candidates)}"
            )
        selected.extend(rng.sample(candidates, SAMPLES_PER_CLASS))

    return selected


def _set_dataset_asset_identity(db, panel: SolarPanel, asset_number: int) -> None:
    if panel.energy_dna is None or panel.energy_dna.last_data_source != "DATASET":
        raise ValueError(f"{panel.serial_number} is not a dataset-backed panel")

    serial_number = f"PV-2026-{asset_number:03d}"
    collision = (
        db.query(SolarPanel)
        .filter(SolarPanel.serial_number == serial_number, SolarPanel.id != panel.id)
        .first()
    )
    if collision is not None:
        raise ValueError(f"{serial_number} is already assigned to another panel")

    panel.name = f"PV Module {asset_number:03d}"
    panel.serial_number = serial_number
    panel.manufacturer = None
    panel.model = None
    panel.panel_type = None
    panel.location = None
    panel.status = PanelStatus.INACTIVE


def _normalize_existing_dataset_assets(db) -> None:
    changed = False
    existing = db.query(SolarPanel).filter_by(serial_number="DATASET-2026-001").first()
    if existing is not None and existing.energy_dna and existing.energy_dna.last_data_source == "DATASET":
        _set_dataset_asset_identity(db, existing, 1)
        changed = True

    for record_number in range(1, SAMPLES_PER_CLASS * len(FAULT_CLASSES) + 1):
        panel = db.query(SolarPanel).filter_by(serial_number=f"DATASET-PV-{record_number:03d}").first()
        if panel is not None and panel.energy_dna and panel.energy_dna.last_data_source == "DATASET":
            _set_dataset_asset_identity(db, panel, record_number + 1)
            changed = True

    if changed:
        db.commit()


def _import_dataset_panel(db, asset_number: int, row: dict) -> str:
    serial_number = f"PV-2026-{asset_number:03d}"
    panel = db.query(SolarPanel).filter(SolarPanel.serial_number == serial_number).first()
    if panel is not None and panel.energy_dna and panel.energy_dna.last_data_source != "DATASET":
        raise ValueError(f"{serial_number} is already assigned to a non-dataset panel")

    if panel is None:
        panel = panel_service.create_panel(
            db,
            PanelCreate(
                name=f"PV Module {asset_number:03d}",
                serial_number=serial_number,
                rated_power=float(row["rated_power"]),
            ),
        )
        panel.status = PanelStatus.INACTIVE
        db.commit()

    existing_reading = (
        db.query(SensorReading)
        .filter(SensorReading.panel_id == panel.id)
        .first()
    )
    if existing_reading is not None:
        return f"{panel.energy_dna_id}: already imported"

    timestamp = pd.to_datetime(row["timestamp"], utc=True).to_pydatetime()
    payload = TelemetryIn(
        panel_id=panel.energy_dna_id,
        timestamp=timestamp,
        voltage=float(row["voltage"]),
        current=float(row["current"]),
        power=float(row["power"]),
        temperature=float(row["temperature"]),
        irradiance=float(row["irradiance"]),
        source="DATASET",
    )
    result = telemetry_service.ingest_reading(db, payload)
    if not result.processed:
        raise ValueError(f"Dataset observation for {panel.energy_dna_id} failed validation")

    age_years = float(row.get("age_years", 0.0) or 0.0)
    features = build_feature_row(
        voltage=payload.voltage,
        current=payload.current,
        power=payload.voltage * payload.current,
        temperature=payload.temperature,
        irradiance=payload.irradiance,
        rated_power=panel.rated_power,
        age_years=age_years,
    )
    health, fault, rul = prediction_service.run_all_predictions(db, panel, features)
    if fault is None:
        raise RuntimeError("The trained fault model did not return a prediction")

    dna = db.query(EnergyDNA).filter(EnergyDNA.panel_id == panel.id).one()
    if health is not None:
        dna.health_score = health.health_score
        dna.health_category = health.health_category
        dna.model_version = health.model_version
    dna.fault_class = fault.fault_class
    dna.fault_probability = fault.probability
    dna.prediction_timestamp = pd.Timestamp.now(tz="UTC").to_pydatetime()
    if fault.fault_class != "Normal":
        dna.fault_count = (dna.fault_count or 0) + 1
    if rul is not None:
        dna.rul_years = rul.rul_years
        dna.rul_is_prototype = rul.is_prototype
    db.commit()

    return f"{panel.energy_dna_id}: {fault.fault_class} ({fault.probability:.0%})"


def main() -> None:
    if not DATASET_PATH.is_file():
        raise FileNotFoundError(f"Prepared dataset not found: {DATASET_PATH}")
    if not get_registry().fault.available:
        raise RuntimeError("The trained fault model is unavailable; no dataset cases were imported")

    cases = select_dataset_cases(DATASET_PATH)
    settings.PREDICTION_ON_EVERY_READING = False

    db = SessionLocal()
    try:
        _normalize_existing_dataset_assets(db)
        first_asset = 2 if db.query(SolarPanel).filter_by(serial_number="PV-2026-001").first() else 1
        for asset_number, row in enumerate(cases, start=first_asset):
            print(_import_dataset_panel(db, asset_number, row))
    finally:
        db.close()


if __name__ == "__main__":
    main()
