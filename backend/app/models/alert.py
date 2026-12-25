import enum
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Enum as SAEnum, Boolean, Text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.database import Base


class AlertLevel(str, enum.Enum):
    INFO = "INFO"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"


class AlertType(str, enum.Enum):
    CRITICAL_HEALTH = "CRITICAL_HEALTH"
    HIGH_TEMPERATURE = "HIGH_TEMPERATURE"
    ABNORMAL_VOLTAGE = "ABNORMAL_VOLTAGE"
    ABNORMAL_CURRENT = "ABNORMAL_CURRENT"
    POWER_DROP = "POWER_DROP"
    FAULT_PREDICTED = "FAULT_PREDICTED"
    MAINTENANCE_DUE = "MAINTENANCE_DUE"
    SENSOR_OFFLINE = "SENSOR_OFFLINE"


class Alert(Base):
    __tablename__ = "alerts"

    id = Column(Integer, primary_key=True)
    panel_id = Column(Integer, ForeignKey("solar_panels.id"), nullable=False, index=True)
    alert_type = Column(SAEnum(AlertType), nullable=False)
    level = Column(SAEnum(AlertLevel), nullable=False)
    message = Column(Text, nullable=False)
    is_acknowledged = Column(Boolean, default=False)
    acknowledged_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    acknowledged_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)

    panel = relationship("SolarPanel", back_populates="alerts")


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    alert_id = Column(Integer, ForeignKey("alerts.id"), nullable=True)
    title = Column(String(150), nullable=False)
    message = Column(Text, nullable=False)
    is_read = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
