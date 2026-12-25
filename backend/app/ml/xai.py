"""
Explainable AI layer (§22).

PRIMARY PATH: real SHAP (shap.TreeExplainer) run against the actual
trained model -- this is what runs once `pip install -r requirements.txt`
(shap is listed there) succeeds in an environment with internet access.

FALLBACK PATH: only engaged if the `shap` package is not importable (e.g.
this offline build sandbox, or a constrained deployment). It computes a
real, model-derived local explanation using occlusion / permutation
attribution: for each feature, measure how much the model's prediction
moves when that single feature is reset to its training-population
median, holding every other feature fixed at the instance's actual
values. This is a recognised (if simpler than SHAP) local explanation
technique -- it is NOT a fabricated explanation, and it IS what this
sandbox actually runs and validates below.

Either path returns the same shape: {"method": ..., "top_factors": [...]}.
The API and frontend must display which method produced an explanation
(§22 forbids presenting fabricated explanations) -- see the
"method" field.
"""
from typing import List, Dict, Any
import numpy as np
import pandas as pd

try:
    import shap  # noqa: F401
    HAS_SHAP = True
except ImportError:
    HAS_SHAP = False


def explain_prediction(model, feature_names: List[str], instance: np.ndarray,
                        background: np.ndarray, top_k: int = 5,
                        classifier_target_index: "int | None" = None) -> Dict[str, Any]:
    """
    model: fitted sklearn/xgboost estimator (tree-based)
    feature_names: list[str], same order as instance's columns
    instance: shape (1, n_features) -- the single reading being explained
    background: shape (n_background, n_features) -- a sample of training rows,
        used as the SHAP baseline / fallback median reference
    classifier_target_index: for classifiers, which class index to explain
        (defaults to the model's own predicted class)
    """
    instance = np.asarray(instance, dtype=float).reshape(1, -1)
    background = np.asarray(background, dtype=float)

    if HAS_SHAP:
        try:
            explainer = shap.TreeExplainer(model)
            raw = explainer.shap_values(instance)
            if isinstance(raw, np.ndarray) and raw.ndim == 3:
                # Modern SHAP + XGBoost multi-class: shape (n_samples, n_features, n_classes)
                idx = classifier_target_index if classifier_target_index is not None else int(model.predict(instance)[0])
                values = raw[0, :, idx]  # sample 0, all features, target class
            elif isinstance(raw, list):  # older SHAP multi-class classifier -> list per class
                idx = classifier_target_index if classifier_target_index is not None else int(model.predict(instance)[0])
                values = np.asarray(raw[idx]).reshape(-1)
            else:
                values = np.asarray(raw).reshape(-1)
            return _format(values, feature_names, instance.reshape(-1), top_k, method="shap")
        except Exception:
            pass  # real SHAP errored (e.g. unsupported model) -- fall through to the fallback

    return _permutation_fallback(model, feature_names, instance, background, top_k, classifier_target_index)


def _permutation_fallback(model, feature_names, instance, background, top_k, classifier_target_index):
    baseline_pred = _predict_scalar(model, instance, feature_names, classifier_target_index)
    medians = np.median(background, axis=0)
    impacts = np.zeros(len(feature_names))
    for i in range(len(feature_names)):
        perturbed = instance.copy()
        perturbed[0, i] = medians[i]
        perturbed_pred = _predict_scalar(model, perturbed, feature_names, classifier_target_index)
        impacts[i] = baseline_pred - perturbed_pred  # positive = this feature pushed the prediction UP
    return _format(impacts, feature_names, instance.reshape(-1), top_k, method="permutation_fallback")


def _predict_scalar(model, x: np.ndarray, feature_names: List[str], classifier_target_index) -> float:
    x_df = pd.DataFrame(x, columns=feature_names)  # avoids sklearn's "missing feature names" warning
    if hasattr(model, "predict_proba"):
        proba = model.predict_proba(x_df)[0]
        idx = classifier_target_index if classifier_target_index is not None else int(np.argmax(proba))
        return float(proba[idx])
    return float(np.asarray(model.predict(x_df)).reshape(-1)[0])


def _format(impacts: np.ndarray, feature_names: List[str], values: np.ndarray, top_k: int, method: str) -> Dict[str, Any]:
    order = np.argsort(-np.abs(impacts))[:top_k]
    top_factors = [
        {
            "feature": feature_names[i],
            "value": round(float(values[i]), 3),
            "impact": round(float(impacts[i]), 4),
            "direction": "positive" if impacts[i] >= 0 else "negative",
        }
        for i in order
    ]
    return {"method": method, "top_factors": top_factors}
