from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field, field_validator


class SMSSettingsIn(BaseModel):
    mobile_number: str = Field(default="", max_length=32)
    is_enabled: bool = True
    notify_on_warning: bool = True
    notify_on_critical: bool = True
    warning_cooldown_minutes: int = Field(default=30, ge=0, le=1440)
    critical_cooldown_minutes: int = Field(default=10, ge=0, le=1440)

    @field_validator("mobile_number")
    @classmethod
    def validate_mobile(cls, v: str) -> str:
        cleaned = "".join(ch for ch in (v or "").strip() if ch.isdigit() or ch == "+")
        if not cleaned:
            return ""
        digits = cleaned.lstrip("+")
        if not digits.isdigit() or not (10 <= len(digits) <= 15):
            raise ValueError("Enter a valid mobile number with 10 to 15 digits (e.g. +919876543210)")
        return cleaned


class SMSSettingsOut(BaseModel):
    mobile_number: str
    registered_accounts: List[Dict[str, Any]] = []
    effective_recipients: List[str] = []
    is_enabled: bool
    notify_on_warning: bool
    notify_on_critical: bool
    warning_cooldown_minutes: int
    critical_cooldown_minutes: int
    active_provider: str
    gateway_configured: bool
    updated_at: Optional[datetime] = None


class SMSNotificationOut(BaseModel):
    id: int
    alert_id: Optional[int] = None
    panel_id: Optional[int] = None
    energy_dna_id: Optional[str] = None
    panel_name: Optional[str] = None
    alert_type: str
    severity: str
    recipient_number: Optional[str] = None
    message_body: str
    status: str
    provider: str
    provider_message_id: Optional[str] = None
    error_detail: Optional[str] = None
    created_at: datetime


class SMSLogsResponse(BaseModel):
    settings: SMSSettingsOut
    counts: Dict[str, int]
    logs: List[SMSNotificationOut]


class SMSTestRequest(BaseModel):
    mobile_number: Optional[str] = Field(default=None, max_length=32)
    severity: str = Field(default="CRITICAL", pattern="^(WARNING|CRITICAL)$")
