"""
Feature engineering, shared by:
  - offline training scripts (scripts/train_*.py) -- batch, vectorised
  - the live prediction service (app/services/prediction_service.py) -- single-row

One shared implementation avoids train/serve skew.

NOCT_C uses the standard crystalline-silicon nominal operating cell temperature.
"""
from typing import Optional, Dict
import numpy as np
import pandas as pd

NOCT_C = 45.0  # nominal operating cell temperature (typical c-Si datasheet value)

FEATURE_COLUMNS = [
    "voltage", "current", "power", "temperature", "irradiance",
    "efficiency", "temp_deviation", "power_rolling_avg", "age_years",
]


def expected_panel_temperature(irradiance: float, ambient_temp: Optional[float] = None) -> float:
    """NOCT-style estimate of panel temperature from irradiance (+ ambient if known)."""
    base = ambient_temp if ambient_temp is not None else 25.0
    return base + (NOCT_C - 20.0) / 800.0 * max(irradiance, 0.0)


def efficiency_ratio(power: float, irradiance: float, rated_power: float) -> float:
    """Performance ratio vs. STC-equivalent expected output at this irradiance."""
    expected = rated_power * max(irradiance, 0.0) / 1000.0
    if expected <= 1e-6:
        return 0.0
    return float(np.clip(power / expected, 0.0, 1.5))


def build_feature_row(voltage, current, power, temperature, irradiance,
                       rated_power, age_years, power_rolling_avg=None,
                       ambient_temp=None) -> Dict[str, float]:
    """Single-reading feature vector used by the live API on each telemetry ingest."""
    eff = efficiency_ratio(power or 0.0, irradiance or 0.0, rated_power or 1.0)
    expected_temp = expected_panel_temperature(irradiance or 0.0, ambient_temp)
    temp_dev = (temperature - expected_temp) if temperature is not None else 0.0
    return {
        "voltage": float(voltage or 0.0),
        "current": float(current or 0.0),
        "power": float(power or 0.0),
        "temperature": float(temperature or 0.0),
        "irradiance": float(irradiance or 0.0),
        "efficiency": eff,
        "temp_deviation": float(temp_dev),
        "power_rolling_avg": float(power_rolling_avg if power_rolling_avg is not None else (power or 0.0)),
        "age_years": float(age_years or 0.0),
    }


def add_rolling_features(df: pd.DataFrame, group_col: str = "panel_id", window: int = 5) -> pd.DataFrame:
    df = df.sort_values([group_col, "timestamp"]).copy()
    df["power_rolling_avg"] = (
        df.groupby(group_col)["power"].transform(lambda s: s.rolling(window=window, min_periods=1).mean())
    )
    return df


def stratified_group_split(df: pd.DataFrame, group_col: str, strata_col: str,
                            test_size: float = 0.2, seed: int = 42):
    """
    Train/test split where entire GROUPS (panels) go to one side or the
    other (no leakage of a panel's rows across both sets), but stratified
    by `strata_col` (e.g. fault scenario) so every stratum keeps at least
    one group in each side whenever it has more than one group available.
    A plain random group split can, on a small/imbalanced set of groups,
    leave a rare class with zero test examples -- this rules that out.
    Returns (train_group_ids: set, test_group_ids: set).
    """
    rng = np.random.default_rng(seed)
    train_groups, test_groups = set(), set()
    for _, sub in df.groupby(strata_col):
        groups = sub[group_col].unique().tolist()
        rng.shuffle(groups)
        n_test = max(1, round(len(groups) * test_size)) if len(groups) > 1 else 0
        test_groups.update(groups[:n_test])
        train_groups.update(groups[n_test:])
    # a group could in principle satisfy two strata (it can't here, since each
    # panel has exactly one scenario) -- guard anyway so sets stay disjoint
    train_groups -= test_groups
    return train_groups, test_groups


def build_training_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Batch feature engineering for the training scripts. Expects columns:
    panel_id, timestamp, voltage, current, power, temperature, irradiance,
    rated_power, age_years (fault_class / health_score / rul_years are
    labels, added by the generator -- not features).
    Vectorised (no row-wise .apply) so it stays fast on large datasets.
    """
    df = add_rolling_features(df)

    expected_power = df["rated_power"] * df["irradiance"].clip(lower=0) / 1000.0
    df["efficiency"] = np.where(
        expected_power > 1e-6,
        (df["power"] / expected_power).clip(0, 1.5),
        0.0,
    )

    baseline_temp = 25.0 + (NOCT_C - 20.0) / 800.0 * df["irradiance"].clip(lower=0)
    df["temp_deviation"] = df["temperature"] - baseline_temp

    return df
