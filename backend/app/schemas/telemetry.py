from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class TelemetryIn(BaseModel):
    """Body for POST /api/v1/telemetry (§8) -- also the shape published over MQTT (§7)."""
    panel_id: str = Field(description="Energy DNA ID, e.g. SDNA-2026-00001")
    timestamp: Optional[datetime] = None
    voltage: float = Field(ge=0, le=100)
    current: float = Field(ge=0, le=40)
    power: Optional[float] = Field(default=None, description="Ignored if voltage & current are present -- recomputed server-side (§4)")
    temperature: float = Field(ge=-20, le=105)
    irradiance: float = Field(ge=0, le=1400)
    humidity: Optional[float] = Field(default=None, ge=0, le=100)
    source: str = Field(default="REAL_SENSOR", pattern="^(REAL_SENSOR|SIMULATION|DATASET)$")


class SensorReadingOut(BaseModel):
    id: int
    panel_id: int
    timestamp: datetime
    voltage: Optional[float] = None
    current: Optional[float] = None
    power: Optional[float] = None
    temperature: Optional[float] = None
    irradiance: Optional[float] = None
    humidity: Optional[float] = None
    source: str

    class Config:
        from_attributes = True


class TelemetryIngestResult(BaseModel):
    """What the ingestion pipeline actually did -- lets the caller (Pi / simulator /
    API tester) confirm each stage really ran, matching §25's numbered pipeline."""
    reading_id: int
    validated: bool
    validation_issues: list[str] = []
    processed: bool
    prediction_triggered: bool
    alerts_created: list[str] = []
    maintenance_generated: bool
