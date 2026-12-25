from datetime import datetime
from typing import Optional
from pydantic import BaseModel


class AlertOut(BaseModel):
    id: int
    panel_id: int
    panel_name: Optional[str] = None
    energy_dna_id: Optional[str] = None
    alert_type: str
    level: str
    message: str
    is_acknowledged: bool
    acknowledged_at: Optional[datetime] = None
    created_at: datetime


class AlertAcknowledge(BaseModel):
    acknowledged: bool = True
