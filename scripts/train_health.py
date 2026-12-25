"""
Offline training script for the panel HEALTH SCORE model (§17, §20, §21).
Never run during an API request -- run manually / on a schedule:

    python scripts/train_health.py [--csv path/to/telemetry.csv]

Loads telemetry with columns: panel_id, timestamp, voltage, current, power,
temperature, irradiance, rated_power, age_years, health_score.
Pass --csv pointing to a real labeled dataset with ground-truth health_score values.

Evaluates on a GROUP-held-out split (entire panels unseen during training,
not just unseen timestamps) so the reported metrics measure generalisation
to panels the model has never seen -- the realistic deployment scenario.

Saves:
    ml_models/health/model.joblib    (real trained model, loaded by the API)
    ml_models/health/metadata.json   (real metrics -- never fabricated, §66)
"""
import sys
import json
import argparse
from pathlib import Path
from datetime import datetime, timezone

import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
import joblib

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
from app.ml.feature_engineering import build_training_features, FEATURE_COLUMNS, stratified_group_split  # noqa: E402

MODEL_DIR = ROOT / "ml_models" / "health"

try:
    from xgboost import XGBRegressor
    HAS_XGB = True
except ImportError:
    HAS_XGB = False


def main(csv_path: str):
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    print(f"[health] loading {csv_path}")
    df = pd.read_csv(csv_path)
    df = build_training_features(df)
    df = df.dropna(subset=FEATURE_COLUMNS + ["health_score"])
    print(f"[health] {len(df):,} usable rows across {df['panel_id'].nunique()} panels")

    # stratify the panel-level split by scenario so rare fault scenarios are
    # guaranteed representation on both sides (see feature_engineering.stratified_group_split)
    strata_col = "scenario" if "scenario" in df.columns else "panel_id"
    train_panels, test_panels = stratified_group_split(df, "panel_id", strata_col, test_size=0.2, seed=42)

    train_mask = df["panel_id"].isin(train_panels)
    test_mask = df["panel_id"].isin(test_panels)

    X = df[FEATURE_COLUMNS]
    y = df["health_score"].astype(float)
    groups = df["panel_id"]

    X_train, X_test = X[train_mask], X[test_mask]
    y_train, y_test = y[train_mask], y[test_mask]

    if HAS_XGB:
        model = XGBRegressor(
            n_estimators=300, max_depth=6, learning_rate=0.05,
            subsample=0.9, colsample_bytree=0.9, random_state=42, n_jobs=-1,
        )
        algorithm = "XGBoost Regressor"
    else:
        from sklearn.ensemble import HistGradientBoostingRegressor
        model = HistGradientBoostingRegressor(
            max_depth=8, learning_rate=0.08, max_iter=300, random_state=42,
        )
        algorithm = "HistGradientBoostingRegressor (scikit-learn fallback -- xgboost not installed in this environment)"

    print(f"[health] training {algorithm} on {len(X_train):,} rows / {groups[train_mask].nunique()} panels ...")
    model.fit(X_train, y_train)

    preds = np.clip(model.predict(X_test), 0, 100)
    metrics = {
        "mae": round(float(mean_absolute_error(y_test, preds)), 3),
        "rmse": round(float(np.sqrt(mean_squared_error(y_test, preds))), 3),
        "r2": round(float(r2_score(y_test, preds)), 4),
        "n_train_rows": int(len(X_train)),
        "n_test_rows": int(len(X_test)),
        "n_train_panels": int(groups[train_mask].nunique()),
        "n_test_panels": int(groups[test_mask].nunique()),
    }

    joblib.dump(
        {
            "model": model, "features": FEATURE_COLUMNS,
            "background": X_train.sample(n=min(300, len(X_train)), random_state=42).to_numpy(),
        },
        MODEL_DIR / "model.joblib",
    )

    if hasattr(model, "feature_importances_"):
        importances = {f: round(float(i), 4) for f, i in zip(FEATURE_COLUMNS, model.feature_importances_)}
    else:
        importances = None

    metadata = {
        "model_name": "health",
        "version": "v1.0.0",
        "algorithm": algorithm,
        "dataset": Path(csv_path).name,
        "training_date": datetime.now(timezone.utc).isoformat(),
        "features": FEATURE_COLUMNS,
        "target": "health_score (0-100)",
        "thresholds": {"excellent": ">=90", "good": ">=75", "warning": ">=50", "critical": "<50"},
        "metrics": metrics,
        "feature_importances": importances,
        "notes": (
            "Split is GROUP-wise by panel_id (every test panel is completely unseen during "
            "training) AND stratified by fault scenario, so rare scenarios are guaranteed "
            "representation on both sides. Measures generalisation to NEW panels, the "
            "realistic situation for a newly-registered physical panel."
        ),
    }
    (MODEL_DIR / "metadata.json").write_text(json.dumps(metadata, indent=2))

    print(f"[health] algorithm = {algorithm}")
    print(f"[health] MAE={metrics['mae']}  RMSE={metrics['rmse']}  R2={metrics['r2']}")
    print(f"[health] saved model -> {MODEL_DIR / 'model.joblib'}")
    print(f"[health] saved metadata -> {MODEL_DIR / 'metadata.json'}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", required=True, help="Path to labeled CSV containing health_score")
    args = parser.parse_args()
    main(args.csv)
