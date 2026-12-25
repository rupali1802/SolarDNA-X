from sqlalchemy import Column, Integer, Float, String, DateTime, ForeignKey, JSON, Boolean
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.database import Base


class HealthPrediction(Base):
    __tablename__ = "health_predictions"

    id = Column(Integer, primary_key=True)
    panel_id = Column(Integer, ForeignKey("solar_panels.id"), nullable=False, index=True)
    health_score = Column(Float, nullable=False)
    health_category = Column(String(20), nullable=False)
    model_version = Column(String(40), nullable=False)
    # {"method": "shap"|"permutation_fallback", "top_factors": [{"feature","impact","direction"}, ...]}
    xai_explanation = Column(JSON)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)

    panel = relationship("SolarPanel", back_populates="health_predictions")


class FaultPrediction(Base):
    __tablename__ = "fault_predictions"

    id = Column(Integer, primary_key=True)
    panel_id = Column(Integer, ForeignKey("solar_panels.id"), nullable=False, index=True)
    fault_class = Column(String(40), nullable=False)
    probability = Column(Float, nullable=False)
    severity = Column(String(20), nullable=False)
    model_version = Column(String(40), nullable=False)
    xai_explanation = Column(JSON)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)

    panel = relationship("SolarPanel", back_populates="fault_predictions")


class RULPrediction(Base):
    __tablename__ = "rul_predictions"

    id = Column(Integer, primary_key=True)
    panel_id = Column(Integer, ForeignKey("solar_panels.id"), nullable=False, index=True)
    rul_years = Column(Float, nullable=False)
    is_prototype = Column(Boolean, default=True)  # see §19
    methodology_note = Column(String(500))
    model_version = Column(String(40), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)

    panel = relationship("SolarPanel", back_populates="rul_predictions")


class ModelVersion(Base):
    """Metadata for each trained model artifact -- powers /admin/models (§57)."""
    __tablename__ = "model_versions"

    id = Column(Integer, primary_key=True)
    model_name = Column(String(40), nullable=False)   # health | fault | rul
    version = Column(String(40), nullable=False)
    algorithm = Column(String(80), nullable=False)
    dataset = Column(String(120), nullable=False)
    training_date = Column(DateTime(timezone=True), nullable=False)
    metrics = Column(JSON)
    status = Column(String(20), default="ACTIVE")
    file_path = Column(String(255))
    created_at = Column(DateTime(timezone=True), server_default=func.now())
