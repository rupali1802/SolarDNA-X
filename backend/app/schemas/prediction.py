from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel


class XAIFactor(BaseModel):
    feature: str
    value: float
    impact: float
    direction: str  # positive | negative


class XAIExplanation(BaseModel):
    method: str  # "shap" | "permutation_fallback"
    top_factors: List[XAIFactor]


class HealthPredictionOut(BaseModel):
    panel_id: int
    health_score: float
    health_category: str
    model_version: str
    xai_explanation: Optional[XAIExplanation] = None
    created_at: datetime


class FaultPredictionOut(BaseModel):
    panel_id: int
    fault_class: str
    probability: float
    severity: str
    model_version: str
    xai_explanation: Optional[XAIExplanation] = None
    created_at: datetime


class RULPredictionOut(BaseModel):
    panel_id: int
    rul_years: float
    is_prototype: bool
    methodology_note: Optional[str] = None
    model_version: str
    created_at: datetime


class PredictionBundleOut(BaseModel):
    """Everything the AI Insights tab needs in one call (§36)."""
    health: Optional[HealthPredictionOut] = None
    fault: Optional[FaultPredictionOut] = None
    rul: Optional[RULPredictionOut] = None


class ModelVersionOut(BaseModel):
    model_name: str
    version: str
    algorithm: str
    dataset: str
    training_date: Optional[datetime] = None
    metrics: Optional[dict] = None
    status: str
