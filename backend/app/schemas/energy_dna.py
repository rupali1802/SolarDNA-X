from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel


class EnergyDNAOut(BaseModel):
    panel_id: int
    energy_dna_id: str
    serial_number: str
    manufacturer: Optional[str] = None
    model: Optional[str] = None
    rated_power: float
    installation_date: Optional[str] = None
    panel_type: Optional[str] = None
    orientation: Optional[str] = None
    tilt_angle: Optional[float] = None

    last_voltage: Optional[float] = None
    last_current: Optional[float] = None
    last_power: Optional[float] = None
    last_temperature: Optional[float] = None
    last_irradiance: Optional[float] = None
    last_efficiency: Optional[float] = None
    last_reading_at: Optional[datetime] = None
    last_data_source: Optional[str] = None

    age_days: Optional[int] = None
    maintenance_count: int = 0
    fault_count: int = 0
    performance_trend: Optional[str] = None
    degradation_trend_pct_per_year: Optional[float] = None

    health_score: Optional[float] = None
    health_category: Optional[str] = None
    fault_class: Optional[str] = None
    fault_probability: Optional[float] = None
    rul_years: Optional[float] = None
    rul_is_prototype: bool = True
    prediction_timestamp: Optional[datetime] = None
    model_version: Optional[str] = None


class TimelineEvent(BaseModel):
    """One entry in the Energy DNA lifecycle timeline (§34)."""
    event_type: str  # INSTALLATION | FAULT | MAINTENANCE | PERFORMANCE_CHANGE | PREDICTION
    timestamp: datetime
    title: str
    detail: Optional[str] = None
    severity: Optional[str] = None


class EnergyDNATimelineOut(BaseModel):
    panel_id: int
    energy_dna_id: str
    events: List[TimelineEvent]
