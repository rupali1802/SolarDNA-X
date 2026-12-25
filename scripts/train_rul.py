"""
Offline training script for REMAINING USEFUL LIFE (RUL), §19, §20, §21.

    python scripts/train_rul.py --csv path/to/labeled_rul_telemetry.csv

Requires real longitudinal degradation/end-of-life data with a rul_years column.
Saves:
    ml_models/rul/model.joblib
    ml_models/rul/metadata.json  (includes is_prototype + methodology_note)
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

MODEL_DIR = ROOT / "ml_models" / "rul"
MAX_TRAIN_ROWS = 150_000

METHODOLOGY_NOTE = (
    "Prototype RUL Estimation trained on longitudinal degradation data. "
    "Predicts years until power output falls persistently 20% below its "
    "post-installation baseline."
)

try:
    from xgboost import XGBRegressor
    HAS_XGB = True
except ImportError:
    HAS_XGB = False


def main(csv_path: str):
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    print(f"[rul] loading {csv_path}")
    df = pd.read_csv(csv_path)
    df = build_training_features(df)
    df = df.dropna(subset=FEATURE_COLUMNS + ["rul_years"])
    print(f"[rul] {len(df):,} usable rows across {df['panel_id'].nunique()} panels")

    strata_col = "scenario" if "scenario" in df.columns else "panel_id"
    train_panels, test_panels = stratified_group_split(df, "panel_id", strata_col, test_size=0.2, seed=42)
    train_mask = df["panel_id"].isin(train_panels).to_numpy()
    test_mask = df["panel_id"].isin(test_panels).to_numpy()

    X = df[FEATURE_COLUMNS]
    y = df["rul_years"].astype(float)
    groups = df["panel_id"]

    X_train, X_test = X[train_mask], X[test_mask]
    y_train, y_test = y[train_mask], y[test_mask]

    if len(X_train) > MAX_TRAIN_ROWS:
        sampled = X_train.sample(n=MAX_TRAIN_ROWS, random_state=42)
        y_train = y_train.loc[sampled.index]
        X_train = sampled
        print(f"[rul] training split subsampled to {MAX_TRAIN_ROWS:,} rows for training efficiency")

    if HAS_XGB:
        model = XGBRegressor(
            n_estimators=250, max_depth=6, learning_rate=0.06,
            subsample=0.9, colsample_bytree=0.9, random_state=42, n_jobs=-1,
        )
        algorithm = "XGBoost Regressor"
    else:
        from sklearn.ensemble import RandomForestRegressor
        model = RandomForestRegressor(
            n_estimators=150, max_depth=12, random_state=42, n_jobs=-1,
        )
        algorithm = "RandomForestRegressor (scikit-learn fallback -- xgboost not installed in this environment)"

    print(f"[rul] training {algorithm} on {len(X_train):,} rows / {groups[train_mask].nunique()} panels ...")
    model.fit(X_train, y_train)

    preds = np.clip(model.predict(X_test), 0, None)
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
        "model_name": "rul",
        "version": "v1.0.0-prototype",
        "is_prototype": True,
        "algorithm": algorithm,
        "dataset": Path(csv_path).name,
        "training_date": datetime.now(timezone.utc).isoformat(),
        "features": FEATURE_COLUMNS,
        "target": "rul_years",
        "methodology_note": METHODOLOGY_NOTE,
        "metrics": metrics,
        "feature_importances": importances,
    }
    (MODEL_DIR / "metadata.json").write_text(json.dumps(metadata, indent=2))

    print(f"[rul] algorithm = {algorithm}")
    print(f"[rul] MAE={metrics['mae']} yrs  RMSE={metrics['rmse']} yrs  R2={metrics['r2']}")
    print(f"[rul] saved model -> {MODEL_DIR / 'model.joblib'}")
    print(f"[rul] saved metadata -> {MODEL_DIR / 'metadata.json'}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", required=True, help="Path to labeled CSV containing rul_years")
    args = parser.parse_args()
    main(args.csv)
