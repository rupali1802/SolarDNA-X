"""
Offline training script for the FAULT CLASSIFICATION model (§18, §20, §21).

    python scripts/train_fault.py [--csv path/to/telemetry.csv]

Defaults to the prepared dataset (data/processed/pv_lifecycle_telemetry.csv,
built from data/raw/pv_lifecycle_prototype-v7.csv).

Evaluation split:
  - When a `split` column (`train`, `validation`, `test`) exists in the CSV,
    uses the dataset's predefined splits directly.
  - Otherwise, when >= 5 distinct panels exist, uses a GROUP-held-out split by panel_id.
  - Otherwise, uses a DATE-held-out split across unseen calendar days.

Trains BOTH XGBoost Classifier and Random Forest Classifier on identical
preprocessing and splits, evaluates both on validation (if present) and held-out
test sets, and selects the winner strictly on held-out TEST Macro F1-score.

Saves:
    ml_models/fault/model.joblib      (best model + label encoder + feature list + background)
    ml_models/fault/metadata.json     (full test metrics, dates, class counts, selection reason)
    ml_models/fault/comparison.json   (XGBoost vs Random Forest comparison metrics)
"""
import sys
import json
import argparse
from pathlib import Path
from datetime import datetime, timezone

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, precision_recall_fscore_support, confusion_matrix
from sklearn.preprocessing import LabelEncoder
from sklearn.utils.class_weight import compute_sample_weight
import joblib

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "scripts"))
from app.ml.feature_engineering import build_training_features, FEATURE_COLUMNS, stratified_group_split  # noqa: E402

MODEL_DIR = ROOT / "ml_models" / "fault"
DEFAULT_CSV = ROOT / "data" / "processed" / "pv_lifecycle_telemetry.csv"
MAX_TRAIN_ROWS = 200_000

try:
    from xgboost import XGBClassifier
    HAS_XGB = True
except ImportError:
    HAS_XGB = False


def _select_date_holdout(df: pd.DataFrame, target_col: str = "fault_class", test_ratio: float = 0.22):
    """Hold out whole calendar dates for testing while keeping every fault class in both splits."""
    dates = pd.to_datetime(df["timestamp"]).dt.date
    df = df.copy()
    df["_date"] = dates
    all_classes = set(df[target_col].unique())
    unique_dates = sorted(df["_date"].unique())
    if len(unique_dates) < 2:
        raise ValueError("Need at least 2 distinct dates for date-grouped evaluation.")

    total_rows = len(df)
    target_test_rows = int(total_rows * test_ratio)
    class_totals = df[target_col].value_counts().to_dict()
    date_class_counts = df.groupby(["_date", target_col]).size().unstack(fill_value=0)

    chosen_test_dates = []
    running_test_rows = 0
    running_test_classes = {c: 0 for c in all_classes}

    candidate_order = list(reversed(unique_dates))
    for d in candidate_order:
        row_counts = date_class_counts.loc[d].to_dict()
        d_total = sum(row_counts.values())
        safe = all(
            (running_test_classes[c] + row_counts.get(c, 0)) <= max(1, int(class_totals[c] * 0.45))
            for c in all_classes
        )
        if not safe:
            continue
        chosen_test_dates.append(d)
        running_test_rows += d_total
        for c, cnt in row_counts.items():
            running_test_classes[c] += cnt
        if running_test_rows >= target_test_rows and all(running_test_classes[c] > 0 for c in all_classes):
            break

    for c in all_classes:
        if running_test_classes[c] == 0:
            for d in candidate_order:
                if d in chosen_test_dates:
                    continue
                row_counts = date_class_counts.loc[d].to_dict()
                if row_counts.get(c, 0) > 0:
                    chosen_test_dates.append(d)
                    for k, cnt in row_counts.items():
                        running_test_classes[k] += cnt
                    break

    test_mask = df["_date"].isin(set(chosen_test_dates)).to_numpy()
    train_mask = ~test_mask
    return train_mask, test_mask, sorted(str(d) for d in chosen_test_dates)


def _stratified_subsample(X_train: pd.DataFrame, y_train: np.ndarray, max_rows: int, seed: int = 42):
    """Subsample majority classes while keeping 100% of rare classes (<= 5,000 rows)."""
    if len(X_train) <= max_rows:
        return X_train, y_train

    rng = np.random.default_rng(seed)
    keep_indices = []
    series_y = pd.Series(y_train, index=X_train.index)
    counts = series_y.value_counts()

    rare_classes = counts[counts <= 5000].index.tolist()
    rare_mask = series_y.isin(rare_classes)
    keep_indices.extend(X_train.index[rare_mask].tolist())

    remaining_budget = max_rows - len(keep_indices)
    major_idx = X_train.index[~rare_mask]
    if remaining_budget > 0 and len(major_idx) > remaining_budget:
        sampled_major = rng.choice(major_idx, size=remaining_budget, replace=False)
        keep_indices.extend(sampled_major.tolist())
    else:
        keep_indices.extend(major_idx.tolist())

    keep_indices = sorted(keep_indices)
    return X_train.loc[keep_indices], series_y.loc[keep_indices].to_numpy()


def _class_dist(y_arr: np.ndarray, le: LabelEncoder) -> dict:
    return {
        str(le.inverse_transform([int(k)])[0]): int(v)
        for k, v in pd.Series(y_arr).value_counts().sort_index().items()
    }


def _evaluate_split(clf, X_eval: pd.DataFrame, y_eval: np.ndarray, le: LabelEncoder) -> dict:
    preds = clf.predict(X_eval)
    acc = accuracy_score(y_eval, preds)
    precision, recall, f1, support = precision_recall_fscore_support(
        y_eval, preds, labels=range(len(le.classes_)), zero_division=0
    )
    macro_p, macro_r, macro_f1, _ = precision_recall_fscore_support(
        y_eval, preds, labels=range(len(le.classes_)), average="macro", zero_division=0
    )
    cm = confusion_matrix(y_eval, preds, labels=range(len(le.classes_))).tolist()
    return {
        "accuracy": round(float(acc), 4),
        "macro_precision": round(float(macro_p), 4),
        "macro_recall": round(float(macro_r), 4),
        "macro_f1": round(float(macro_f1), 4),
        "per_class": {
            cls: {
                "precision": round(float(precision[i]), 4),
                "recall": round(float(recall[i]), 4),
                "f1": round(float(f1[i]), 4),
                "support": int(support[i]),
            }
            for i, cls in enumerate(le.classes_)
        },
        "confusion_matrix": cm,
        "confusion_matrix_labels": le.classes_.tolist(),
        "n_rows": int(len(X_eval)),
    }


def main(csv_path: str):
    csv_file = Path(csv_path)
    if not csv_file.exists() and csv_file == DEFAULT_CSV:
        from prepare_pv_dataset import build_panel_dataset
        build_panel_dataset()

    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    print(f"[fault] loading {csv_file}")
    df = pd.read_csv(csv_file)
    df = build_training_features(df)
    df = df.dropna(subset=FEATURE_COLUMNS + ["fault_class"]).reset_index(drop=True)

    present_classes = sorted(df["fault_class"].unique().tolist())
    print(f"[fault] classes present in dataset: {present_classes}")

    le = LabelEncoder()
    y_all = le.fit_transform(df["fault_class"])
    X = df[FEATURE_COLUMNS]
    groups = df["panel_id"]

    df["_date"] = pd.to_datetime(df["timestamp"]).dt.date
    all_dates = sorted(str(d) for d in df["_date"].unique())

    has_predefined_split = (
        "split" in df.columns
        and {"train", "test"}.issubset(set(df["split"].astype(str).str.strip().str.lower().unique()))
    )

    val_mask = None
    val_dates = []
    val_days = []
    train_days = []
    test_days = []

    if has_predefined_split:
        split_series = df["split"].astype(str).str.strip().str.lower()
        train_mask = (split_series == "train").to_numpy()
        test_mask = (split_series == "test").to_numpy()
        if "validation" in set(split_series.unique()):
            val_mask = (split_series == "validation").to_numpy()
            val_dates = sorted(str(d) for d in df.loc[val_mask, "_date"].unique())
            if "day" in df.columns:
                val_days = sorted(int(x) for x in df.loc[val_mask, "day"].unique())

        train_dates = sorted(str(d) for d in df.loc[train_mask, "_date"].unique())
        test_dates = sorted(str(d) for d in df.loc[test_mask, "_date"].unique())
        if "day" in df.columns:
            train_days = sorted(int(x) for x in df.loc[train_mask, "day"].unique())
            test_days = sorted(int(x) for x in df.loc[test_mask, "day"].unique())

        if train_days:
            split_note = (
                f"Predefined chronological day-wise split from dataset `split` column "
                f"(train days: {train_days[0]}-{train_days[-1]}, "
                f"validation days: {f'{val_days[0]}-{val_days[-1]}' if val_days else 'none'}, "
                f"test days: {f'{test_days[0]}-{test_days[-1]}' if test_days else '?'})."
            )
        else:
            split_note = (
                f"Predefined `split` column from dataset "
                f"(train={int(train_mask.sum()):,}, "
                f"validation={int(val_mask.sum()) if val_mask is not None else 0:,}, "
                f"test={int(test_mask.sum()):,})."
            )
    elif groups.nunique() >= 5:
        strata_col = "scenario" if "scenario" in df.columns else "fault_class"
        train_panels, test_panels = stratified_group_split(df, "panel_id", strata_col, test_size=0.2, seed=42)
        train_mask = df["panel_id"].isin(train_panels).to_numpy()
        test_mask = df["panel_id"].isin(test_panels).to_numpy()
        train_dates = sorted(str(d) for d in df.loc[train_mask, "_date"].unique())
        test_dates = sorted(str(d) for d in df.loc[test_mask, "_date"].unique())
        split_note = (
            "GROUP-wise split by panel_id (test panels unseen during training), "
            "stratified by fault scenario/class."
        )
    else:
        train_mask, test_mask, test_dates = _select_date_holdout(df, target_col="fault_class", test_ratio=0.22)
        train_dates = sorted(str(d) for d in df.loc[train_mask, "_date"].unique())
        split_note = (
            f"DATE-wise held-out split across {groups.nunique()} PV strings (test dates unseen during training: "
            f"{', '.join(test_dates)}). Balanced sample weights compensate for rare-fault class imbalance."
        )

    X_train, y_train = X[train_mask], y_all[train_mask]
    X_test, y_test = X[test_mask], y_all[test_mask]
    X_val = X[val_mask] if val_mask is not None and val_mask.any() else None
    y_val = y_all[val_mask] if val_mask is not None and val_mask.any() else None

    X_train, y_train = _stratified_subsample(X_train, y_train, MAX_TRAIN_ROWS, seed=42)

    train_dist = _class_dist(y_train, le)
    val_dist = _class_dist(y_val, le) if y_val is not None else {}
    test_dist = _class_dist(y_test, le)

    def _build_entry(name, clf):
        res = {
            "algorithm": name,
            **_evaluate_split(clf, X_test, y_test, le),
            "n_train_rows": int(len(X_train)),
            "n_test_rows": int(len(X_test)),
        }
        if X_val is not None and y_val is not None:
            res["validation_metrics"] = _evaluate_split(clf, X_val, y_val, le)
            res["n_validation_rows"] = int(len(X_val))
        return res

    candidates = []

    if HAS_XGB:
        sample_weights = compute_sample_weight(class_weight="balanced", y=y_train)
        xgb_model = XGBClassifier(
            n_estimators=250,
            max_depth=7,
            learning_rate=0.06,
            subsample=0.9,
            colsample_bytree=0.9,
            tree_method="hist",
            random_state=42,
            n_jobs=-1,
            eval_metric="mlogloss",
        )
        xgb_algo = "XGBoost Classifier (XGBClassifier, tree_method=hist)"
        print(f"[fault] training {xgb_algo} on {len(X_train):,} rows ...")
        xgb_model.fit(X_train, y_train, sample_weight=sample_weights)
        candidates.append((xgb_model, _build_entry(xgb_algo, xgb_model)))

    rf_model = RandomForestClassifier(
        n_estimators=150,
        max_depth=14,
        class_weight="balanced",
        random_state=42,
        n_jobs=-1,
    )
    rf_algo = "RandomForestClassifier (scikit-learn, n_estimators=150, max_depth=14, class_weight=balanced)"
    print(f"[fault] training {rf_algo} on {len(X_train):,} rows ...")
    rf_model.fit(X_train, y_train)
    candidates.append((rf_model, _build_entry(rf_algo, rf_model)))

    # Select best model strictly based on held-out TEST performance (macro_f1, then accuracy)
    candidates.sort(key=lambda item: (item[1]["macro_f1"], item[1]["accuracy"]), reverse=True)
    model, metrics = candidates[0]
    algorithm = metrics["algorithm"]

    if len(candidates) > 1:
        other = candidates[1][1]
        selection_reason = (
            f"Selected {algorithm} based on held-out TEST performance: "
            f"Macro F1={metrics['macro_f1']:.4f}, Accuracy={metrics['accuracy']:.4f} "
            f"vs. {other['algorithm']} (Macro F1={other['macro_f1']:.4f}, Accuracy={other['accuracy']:.4f})."
        )
    else:
        selection_reason = f"Selected {algorithm} (only candidate available)."

    joblib.dump(
        {
            "model": model, "features": FEATURE_COLUMNS, "label_encoder": le,
            "background": X_train.sample(n=min(300, len(X_train)), random_state=42).to_numpy(),
        },
        MODEL_DIR / "model.joblib",
    )

    if hasattr(model, "feature_importances_"):
        importances = {f: round(float(i), 4) for f, i in zip(FEATURE_COLUMNS, model.feature_importances_)}
    else:
        importances = None

    dataset_label = "pv_lifecycle_prototype-v7.csv" if csv_file == DEFAULT_CSV else csv_file.name

    comparison = {
        "dataset": dataset_label,
        "train_dates": train_dates,
        "validation_dates": val_dates,
        "test_dates": test_dates,
        "train_days": train_days,
        "validation_days": val_days,
        "test_days": test_days,
        "all_dates": all_dates,
        "train_class_distribution": train_dist,
        "validation_class_distribution": val_dist,
        "test_class_distribution": test_dist,
        "selection_criterion": "Held-out test Macro F1-score (tie-breaker: test Accuracy)",
        "selection_reason": selection_reason,
        "models": [c[1] for c in candidates],
    }
    (MODEL_DIR / "comparison.json").write_text(json.dumps(comparison, indent=2))

    metadata = {
        "model_name": "fault",
        "version": "v3.0.0",
        "algorithm": algorithm,
        "dataset": dataset_label,
        "training_date": datetime.now(timezone.utc).isoformat(),
        "features": FEATURE_COLUMNS,
        "target": "fault_class",
        "classes": le.classes_.tolist(),
        "train_dates": train_dates,
        "validation_dates": val_dates,
        "test_dates": test_dates,
        "train_days": train_days,
        "validation_days": val_days,
        "test_days": test_days,
        "train_class_distribution": train_dist,
        "validation_class_distribution": val_dist,
        "test_class_distribution": test_dist,
        "metrics": metrics,
        "feature_importances": importances,
        "selection_reason": selection_reason,
        "notes": split_note,
    }
    (MODEL_DIR / "metadata.json").write_text(json.dumps(metadata, indent=2))

    print(f"\n[fault] {selection_reason}")
    for _, m in candidates:
        print(f"\n[fault] === {m['algorithm']} ===")
        if "validation_metrics" in m:
            vm = m["validation_metrics"]
            print(f"        [VAL  n={vm['n_rows']:,}] accuracy={vm['accuracy']:.4f}  macro_precision={vm['macro_precision']:.4f}  macro_recall={vm['macro_recall']:.4f}  macro_f1={vm['macro_f1']:.4f}")
        print(f"        [TEST n={m['n_rows']:,}] accuracy={m['accuracy']:.4f}  macro_precision={m['macro_precision']:.4f}  macro_recall={m['macro_recall']:.4f}  macro_f1={m['macro_f1']:.4f}")
        for cls, cm_stats in m["per_class"].items():
            print(f"        {cls:<20} precision={cm_stats['precision']:.4f} recall={cm_stats['recall']:.4f} f1={cm_stats['f1']:.4f} n={cm_stats['support']}")
    print(f"\n[fault] saved model -> {MODEL_DIR / 'model.joblib'}")
    print(f"[fault] saved metadata -> {MODEL_DIR / 'metadata.json'}")
    print(f"[fault] saved comparison -> {MODEL_DIR / 'comparison.json'}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", default=str(DEFAULT_CSV))
    args = parser.parse_args()
    main(args.csv)
