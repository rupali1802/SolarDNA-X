"""
Data-quality validation applied to every incoming reading before it
becomes a "processed" reading. See spec §14/§15.

Raw readings are NEVER deleted or overwritten -- this module only
flags/labels; the caller decides what to do with flagged rows.
"""
from dataclasses import dataclass, field
from typing import Optional, List
import numpy as np

# Physically-plausible sensor bounds. Tune per your real hardware if needed.
BOUNDS = {
    "voltage": (0.0, 100.0),
    "current": (0.0, 40.0),
    "temperature": (-20.0, 105.0),
    "irradiance": (0.0, 1400.0),
    "humidity": (0.0, 100.0),
}


@dataclass
class ValidationResult:
    is_valid: bool
    issues: List[str] = field(default_factory=list)


def validate_reading(voltage, current, temperature, irradiance, humidity=None) -> ValidationResult:
    issues: List[str] = []
    is_valid = True

    required = {"voltage": voltage, "current": current, "temperature": temperature, "irradiance": irradiance}
    for name, val in required.items():
        if val is None:
            issues.append(f"missing {name}")
            is_valid = False
            continue
        lo, hi = BOUNDS[name]
        if val < lo or val > hi:
            issues.append(f"{name}={val} outside plausible range [{lo},{hi}]")
            is_valid = False

    if voltage is not None and voltage < 0:
        issues.append("negative voltage")
        is_valid = False
    if current is not None and current < 0:
        issues.append("negative current")
        is_valid = False
    if humidity is not None and not (BOUNDS["humidity"][0] <= humidity <= BOUNDS["humidity"][1]):
        issues.append("humidity outside [0,100]")

    return ValidationResult(is_valid=is_valid, issues=issues)


def detect_outlier_zscore(value: Optional[float], history: List[float], z_thresh: float = 3.5) -> bool:
    """Flags a spike relative to recent same-panel history (§14)."""
    if value is None or len(history) < 5:
        return False
    arr = np.array([h for h in history if h is not None], dtype=float)
    if arr.size < 5:
        return False
    mean, std = arr.mean(), arr.std()
    if std < 1e-6:
        return False
    return bool(abs(value - mean) / std > z_thresh)


def compute_power(voltage: Optional[float], current: Optional[float], reported_power: Optional[float]) -> Optional[float]:
    """Power = V x I whenever both are available -- never blindly trust an
    incoming 'power' field on its own (§4)."""
    if voltage is not None and current is not None:
        return round(voltage * current, 4)
    return reported_power
