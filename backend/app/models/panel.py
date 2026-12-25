import enum
from sqlalchemy import Column, Integer, String, Float, Date, DateTime, Enum as SAEnum
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.database import Base


class PanelStatus(str, enum.Enum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"
    MAINTENANCE = "MAINTENANCE"
    DECOMMISSIONED = "DECOMMISSIONED"


class SolarPanel(Base):
    __tablename__ = "solar_panels"

    id = Column(Integer, primary_key=True)
    energy_dna_id = Column(String(30), unique=True, nullable=False, index=True)
    serial_number = Column(String(80), unique=True, nullable=False, index=True)
    name = Column(String(120), nullable=False)
    manufacturer = Column(String(120))
    model = Column(String(120))
    panel_type = Column(String(60))
    rated_power = Column(Float, nullable=False)  # Watts (STC)
    installation_date = Column(Date)
    location = Column(String(255))
    latitude = Column(Float)
    longitude = Column(Float)
    orientation = Column(String(20))
    tilt_angle = Column(Float)
    expected_lifetime = Column(Integer)  # years
    status = Column(SAEnum(PanelStatus), default=PanelStatus.ACTIVE, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    energy_dna = relationship("EnergyDNA", back_populates="panel", uselist=False, cascade="all, delete-orphan")
    sensor_readings = relationship("SensorReading", back_populates="panel", cascade="all, delete-orphan")
    processed_readings = relationship("ProcessedReading", back_populates="panel", cascade="all, delete-orphan")
    health_predictions = relationship("HealthPrediction", back_populates="panel", cascade="all, delete-orphan")
    fault_predictions = relationship("FaultPrediction", back_populates="panel", cascade="all, delete-orphan")
    rul_predictions = relationship("RULPrediction", back_populates="panel", cascade="all, delete-orphan")
    maintenance_records = relationship("MaintenanceRecord", back_populates="panel", cascade="all, delete-orphan")
    alerts = relationship("Alert", back_populates="panel", cascade="all, delete-orphan")
