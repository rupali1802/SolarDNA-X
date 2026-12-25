from datetime import date, datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field


class PanelCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    serial_number: str = Field(min_length=2, max_length=80)
    manufacturer: Optional[str] = None
    model: Optional[str] = None
    panel_type: Optional[str] = None
    rated_power: float = Field(gt=0, description="Watts, STC")
    installation_date: Optional[date] = None
    location: Optional[str] = None
    latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    longitude: Optional[float] = Field(default=None, ge=-180, le=180)
    orientation: Optional[str] = None
    tilt_angle: Optional[float] = Field(default=None, ge=0, le=90)
    expected_lifetime: Optional[int] = Field(default=25, gt=0)


class PanelUpdate(BaseModel):
    name: Optional[str] = None
    manufacturer: Optional[str] = None
    model: Optional[str] = None
    panel_type: Optional[str] = None
    rated_power: Optional[float] = Field(default=None, gt=0)
    location: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    orientation: Optional[str] = None
    tilt_angle: Optional[float] = None
    expected_lifetime: Optional[int] = None
    status: Optional[str] = None


class PanelOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    energy_dna_id: str
    serial_number: str
    name: str
    manufacturer: Optional[str] = None
    model: Optional[str] = None
    panel_type: Optional[str] = None
    rated_power: float
    installation_date: Optional[date] = None
    location: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    orientation: Optional[str] = None
    tilt_angle: Optional[float] = None
    expected_lifetime: Optional[int] = None
    status: str
    created_at: datetime
    updated_at: datetime


class PanelListItem(BaseModel):
    """Row shape for the /panels table (§31) -- includes rolled-up Energy DNA fields."""
    id: int
    energy_dna_id: str
    name: str
    location: Optional[str] = None
    last_power: Optional[float] = None
    health_score: Optional[float] = None
    health_category: Optional[str] = None
    status: str
    last_reading_at: Optional[datetime] = None
    last_data_source: Optional[str] = None
    is_stale: bool = False
