import enum
from sqlalchemy import Column, Integer, Float, DateTime, ForeignKey, Enum as SAEnum, Boolean
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.database import Base


class DataSource(str, enum.Enum):
    """Mandatory provenance tag -- see §13. Never left ambiguous."""
    REAL_SENSOR = "REAL_SENSOR"
    SIMULATION = "SIMULATION"
    DATASET = "DATASET"


class SensorReading(Base):
    """Raw, as-received telemetry. Never deleted/overwritten (§14)."""
    __tablename__ = "sensor_readings"

    id = Column(Integer, primary_key=True)
    panel_id = Column(Integer, ForeignKey("solar_panels.id"), nullable=False, index=True)
    timestamp = Column(DateTime(timezone=True), nullable=False, index=True)
    voltage = Column(Float)
    current = Column(Float)
    power = Column(Float)          # recalculated server-side if voltage & current present (§4)
    temperature = Column(Float)
    irradiance = Column(Float)
    humidity = Column(Float, nullable=True)
    source = Column(SAEnum(DataSource), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    panel = relationship("SolarPanel", back_populates="sensor_readings")
    processed = relationship("ProcessedReading", back_populates="raw_reading", uselist=False)


class ProcessedReading(Base):
    """Output of the preprocessing pipeline (§15), kept separate from raw data."""
    __tablename__ = "processed_readings"

    id = Column(Integer, primary_key=True)
    raw_reading_id = Column(Integer, ForeignKey("sensor_readings.id"), unique=True, nullable=False)
    panel_id = Column(Integer, ForeignKey("solar_panels.id"), nullable=False, index=True)
    timestamp = Column(DateTime(timezone=True), nullable=False, index=True)

    voltage = Column(Float)
    current = Column(Float)
    power = Column(Float)
    temperature = Column(Float)
    irradiance = Column(Float)
    efficiency = Column(Float)            # power / rated_power, irradiance-normalised
    power_rolling_avg = Column(Float)     # short-window rolling mean (noise smoothing)
    temp_deviation = Column(Float)        # actual temp vs. irradiance-expected temp
    is_outlier = Column(Boolean, default=False)
    was_imputed = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    raw_reading = relationship("SensorReading", back_populates="processed")
    panel = relationship("SolarPanel", back_populates="processed_readings")
