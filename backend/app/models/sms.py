import enum
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Enum as SAEnum, Boolean, Text
from sqlalchemy.sql import func

from app.core.database import Base


class SMSDeliveryStatus(str, enum.Enum):
    SENT = "SENT"
    SIMULATED = "SIMULATED"
    SUPPRESSED_COOLDOWN = "SUPPRESSED_COOLDOWN"
    FAILED = "FAILED"
    SKIPPED_DISABLED = "SKIPPED_DISABLED"
    SKIPPED_NO_RECIPIENT = "SKIPPED_NO_RECIPIENT"


class SMSSettings(Base):
    """Stores the registered recipient mobile number and SMS alert cooldown policy."""

    __tablename__ = "sms_settings"

    id = Column(Integer, primary_key=True)
    mobile_number = Column(String(32), nullable=False, default="")
    is_enabled = Column(Boolean, nullable=False, default=True)
    notify_on_warning = Column(Boolean, nullable=False, default=True)
    notify_on_critical = Column(Boolean, nullable=False, default=True)
    warning_cooldown_minutes = Column(Integer, nullable=False, default=30)
    critical_cooldown_minutes = Column(Integer, nullable=False, default=10)
    updated_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class SMSNotificationLog(Base):
    """Audit trail of SMS alert notifications and cooldown-suppressed duplicates."""

    __tablename__ = "sms_logs"

    id = Column(Integer, primary_key=True)
    alert_id = Column(Integer, ForeignKey("alerts.id"), nullable=True, index=True)
    panel_id = Column(Integer, ForeignKey("solar_panels.id"), nullable=True, index=True)
    energy_dna_id = Column(String(32), nullable=True)
    panel_name = Column(String(120), nullable=True)
    alert_type = Column(String(50), nullable=False)
    severity = Column(String(20), nullable=False)
    recipient_number = Column(String(32), nullable=True)
    message_body = Column(Text, nullable=False)
    status = Column(SAEnum(SMSDeliveryStatus), nullable=False, index=True)
    provider = Column(String(30), nullable=False, default="simulation")
    provider_message_id = Column(String(120), nullable=True)
    error_detail = Column(Text, nullable=True)
    cooldown_key = Column(String(120), nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)
