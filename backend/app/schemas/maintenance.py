from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class MaintenanceCreate(BaseModel):
    panel_id: int
    issue: str = Field(min_length=1, max_length=255)
    recommendation: str = Field(min_length=1)
    reason: Optional[str] = None
    priority: str = Field(pattern="^(LOW|MEDIUM|HIGH|CRITICAL)$")
    technician: Optional[str] = None


class MaintenanceUpdate(BaseModel):
    status: Optional[str] = Field(default=None, pattern="^(OPEN|IN_PROGRESS|RESOLVED|CANCELLED)$")
    technician: Optional[str] = None
    priority: Optional[str] = Field(default=None, pattern="^(LOW|MEDIUM|HIGH|CRITICAL)$")


class MaintenanceOut(BaseModel):
    id: int
    panel_id: int
    panel_name: Optional[str] = None
    energy_dna_id: Optional[str] = None
    issue: str
    recommendation: str
    reason: Optional[str] = None
    priority: str
    status: str
    technician: Optional[str] = None
    auto_generated: bool
    generated_at: datetime
    resolved_at: Optional[datetime] = None
