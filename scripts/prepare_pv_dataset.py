"""
Prepare the unified SolarDNA-X training dataset from:

  - data/raw/pv_lifecycle_prototype-v7.csv

Columns in pv_lifecycle_prototype-v7.csv:
  Voltage, Current, Temperature, Irradiance, Power, Efficiency, Fault_Type, Split

Transforms it into the SolarDNA-X feature engineering schema:
  panel_id, timestamp, voltage, current, power, temperature, irradiance,
  rated_power, age_years, fault_class, split, source

Notes:
  - Power is recomputed as voltage * current to match live ingestion
    (app/ml/preprocessing.py), preventing train/serve skew.
  - Because the raw CSV contains independent snapshot observations without
    panel_id or timestamp columns, each row receives a distinct snapshot
    panel_id (PV-PROTO-00001...) so rolling power does not bleed across
    unrelated neighboring rows (power_rolling_avg equals snapshot power).
"""
from datetime import datetime, timedelta
from pathlib import Path
import pandas as pd


ROOT = Path(__file__).resolve().parent.parent
RAW_PATH = ROOT / "data" / "raw" / "pv_lifecycle_prototype-v7.csv"
OUT_PATH = ROOT / "data" / "processed" / "pv_lifecycle_telemetry.csv"
SAMPLE_OUT_PATH = ROOT / "data" / "processed" / "sample_pv_lifecycle.csv"

# Normal median P / (Irradiance / 1000) is ~100.8 W -> nominal 100 W STC rating
DEFAULT_RATED_POWER_W = 100.0
DEFAULT_AGE_YEARS = 0.0
BASE_DATE = datetime(2026, 1, 1, 0, 0, 0)


def build_panel_dataset(
    raw_path: Path = RAW_PATH,
    out_path: Path = OUT_PATH,
) -> pd.DataFrame:
    if not raw_path.exists():
        raise FileNotFoundError(f"Raw dataset not found: {raw_path}")

    df = pd.read_csv(raw_path)

    required_cols = {
        "Voltage", "Current", "Temperature", "Irradiance",
        "Power", "Efficiency", "Fault_Type", "Split",
    }
    missing = required_cols - set(df.columns)
    if missing:
        raise ValueError(f"Missing required columns in {raw_path}: {sorted(missing)}")

    n = len(df)
    timestamps = [
        (BASE_DATE + timedelta(seconds=10 * i)).strftime("%Y-%m-%d %H:%M:%S")
        for i in range(n)
    ]

    voltage = df["Voltage"].astype(float).clip(lower=0.0)
    current = df["Current"].astype(float).clip(lower=0.0)

    out_df = pd.DataFrame({
        "panel_id": [f"PV-PROTO-{i + 1:05d}" for i in range(n)],
        "timestamp": timestamps,
        "voltage": voltage,
        "current": current,
        "power": (voltage * current).round(4),
        "temperature": df["Temperature"].astype(float),
        "irradiance": df["Irradiance"].astype(float).clip(lower=0.0),
        "rated_power": DEFAULT_RATED_POWER_W,
        "age_years": DEFAULT_AGE_YEARS,
        "fault_class": df["Fault_Type"].astype(str).str.strip(),
        "split": df["Split"].astype(str).str.strip().str.lower(),
        "source": "PV_LIFECYCLE_PROTOTYPE_V7",
    })

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_df.to_csv(out_path, index=False)

    # Save a small stratified test sample (5 rows per class) for smoke tests / inspection
    test_rows = out_df[out_df["split"] == "test"]
    sample_source = test_rows if len(test_rows) > 0 else out_df
    sample_parts = [
        grp.head(5) for _, grp in sample_source.groupby("fault_class", sort=True)
    ]
    if sample_parts:
        pd.concat(sample_parts, ignore_index=True).to_csv(SAMPLE_OUT_PATH, index=False)

    print(f"[prepare] Prepared {len(out_df):,} rows from {raw_path.name} -> {out_path}")
    print(f"[prepare] Split counts:\n{out_df['split'].value_counts().to_string()}")
    print(f"[prepare] Fault class distribution:\n{out_df['fault_class'].value_counts().to_string()}")
    return out_df


if __name__ == "__main__":
    build_panel_dataset()
