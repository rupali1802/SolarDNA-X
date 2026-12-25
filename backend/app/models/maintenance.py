import enum
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Enum as SAEnum, Text, Boolean
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.database import Base


class MaintenancePriority(str, enum.Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class MaintenanceStatus(str, enum.Enum):
    OPEN = "OPEN"
    IN_PROGRESS = "IN_PROGRESS"
    RESOLVED = "RESOLVED"
    CANCELLED = "CANCELLED"


class MaintenanceRecord(Base):
    __tablename__ = "maintenance_records"

    id = Column(Integer, primary_key=True)
    panel_id = Column(Integer, ForeignKey("solar_panels.id"), nullable=False, index=True)
    issue = Column(String(255), nullable=False)
    recommendation = Column(Text, nullable=False)
    reason = Column(Text)
    priority = Column(SAEnum(MaintenancePriority), nullable=False)
    status = Column(SAEnum(MaintenanceStatus), default=MaintenanceStatus.OPEN, nullable=False)
    technician = Column(String(120))
    technician_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    auto_generated = Column(Boolean, default=False)  # produced by the recommendation engine, §23
    generated_at = Column(DateTime(timezone=True), server_default=func.now())
    resolved_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    panel = relationship("SolarPanel", back_populates="maintenance_records")
    technician_user = relationship("User", back_populates="maintenance_records")
