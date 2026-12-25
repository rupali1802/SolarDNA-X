from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, Boolean
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.database import Base


class EnergyDNA(Base):
    """
    The panel's living lifecycle profile (current-state snapshot).
    Full history lives in sensor_readings / *_predictions / maintenance_records /
    alerts, which this table references indirectly via panel_id -- we never
    overwrite those, only this rolled-up snapshot. See §16.
    """
    __tablename__ = "energy_dna"

    id = Column(Integer, primary_key=True)
    panel_id = Column(Integer, ForeignKey("solar_panels.id"), unique=True, nullable=False)

    # OPERATIONAL (latest reading snapshot)
    last_voltage = Column(Float)
    last_current = Column(Float)
    last_power = Column(Float)
    last_temperature = Column(Float)
    last_irradiance = Column(Float)
    last_efficiency = Column(Float)
    last_reading_at = Column(DateTime(timezone=True))
    last_data_source = Column(String(20))

    # LIFECYCLE
    age_days = Column(Integer, default=0)
    maintenance_count = Column(Integer, default=0)
    fault_count = Column(Integer, default=0)
    performance_trend = Column(String(20))  # IMPROVING | STABLE | DECLINING
    degradation_trend_pct_per_year = Column(Float)

    # AI (latest prediction snapshot)
    health_score = Column(Float)
    health_category = Column(String(20))
    fault_class = Column(String(40))
    fault_probability = Column(Float)
    rul_years = Column(Float)
    rul_is_prototype = Column(Boolean, default=True)  # see §19 -- true until real field-lifetime data exists
    prediction_timestamp = Column(DateTime(timezone=True))
    model_version = Column(String(40))

    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    panel = relationship("SolarPanel", back_populates="energy_dna")
