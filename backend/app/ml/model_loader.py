"""
Loads trained model artifacts + metadata from ml_models/ ONCE (module-level
singleton), never re-trains during a request (§20). Powers both the
prediction service and the /admin/models page (§57).
"""
from pathlib import Path
from typing import Optional
import json
import joblib

from app.core.config import settings


class LoadedModel:
    def __init__(self, name: str, ml_dir: Path):
        self.name = name
        self.dir = ml_dir / name
        self.model = None
        self.features = None
        self.label_encoder = None
        self.background = None
        self.metadata: dict = {}
        self.available = False
        self._load()

    def _load(self):
        model_path = self.dir / "model.joblib"
        meta_path = self.dir / "metadata.json"
        if model_path.exists():
            bundle = joblib.load(model_path)
            self.model = bundle["model"]
            self.features = bundle["features"]
            self.label_encoder = bundle.get("label_encoder")
            self.background = bundle.get("background")
            self.available = True
        if meta_path.exists():
            self.metadata = json.loads(meta_path.read_text())

    @property
    def version(self) -> str:
        return self.metadata.get("version", "unavailable")

    @property
    def algorithm(self) -> str:
        return self.metadata.get("algorithm", "unavailable")


class ModelRegistry:
    def __init__(self):
        backend_dir = Path(__file__).resolve().parents[2]  # .../backend
        ml_dir = (backend_dir / settings.ML_MODELS_DIR).resolve()
        self.ml_dir = ml_dir
        self.health = LoadedModel("health", ml_dir)
        self.fault = LoadedModel("fault", ml_dir)
        self.rul = LoadedModel("rul", ml_dir)

    def status(self) -> dict:
        return {
            name: {
                "available": m.available,
                "version": m.version,
                "algorithm": m.algorithm,
                "training_date": m.metadata.get("training_date"),
                "metrics": m.metadata.get("metrics"),
            }
            for name, m in [("health", self.health), ("fault", self.fault), ("rul", self.rul)]
        }


_registry: Optional[ModelRegistry] = None


def get_registry() -> ModelRegistry:
    global _registry
    if _registry is None:
        _registry = ModelRegistry()
    return _registry
