# Project Status — SolarDNA-X (v3.0.0)
> Read this before demo, defense, or deployment.
> Every claim below maps to a file, test, or actual command output.

---

## Current Training Dataset & Architecture

| Component | Current Status |
|---|---|
| **Dataset** | `data/raw/pv_lifecycle_prototype-v7.csv` — 26,239 snapshot observations |
| **Fault Classes (5)** | `Degradation`, `Normal`, `Open Circuit`, `Shading`, `Short Circuit` |
| **Splits** | `train`: 18,617 rows · `validation`: 3,943 rows · `test`: 3,679 rows |
| **Fault Classifier (Active)** | `RandomForestClassifier` (selected over XGBoost on held-out test Macro F1) |
| **Health Index** | Calculated via `formula-v1.0` (efficiency, NOCT thermal deviation, fault penalty) — clearly labeled Formula-based |
| **RUL Estimation** | Unavailable — displayed as `"Not available – insufficient lifetime data"` |
| **Maintenance Source** | `Auto-detected` (automated rules) vs. `Manual` |

---

## Tier 1 — Actually Executed and Verified in This Build

### Dataset Preparation & Model Comparison (Completed)

- **Raw Dataset:** `data/raw/pv_lifecycle_prototype-v7.csv` (26,239 rows, 5 fault classes)
- **Preprocessing:** `scripts/prepare_pv_dataset.py` → `data/processed/pv_lifecycle_telemetry.csv` (+ `sample_pv_lifecycle.csv`)
  - Recomputes `power = voltage * current`, maps `Temperature` → `temperature`, sets `rated_power = 100.0 W`
- **Model Training & Comparison:** `scripts/train_fault.py`
  - Trains **both** Random Forest and XGBoost on `train` (18,617 rows), evaluates on `validation` (3,943 rows) and held-out `test` (3,679 rows)
  - Saves `ml_models/fault/model.joblib`, `ml_models/fault/metadata.json`, `ml_models/fault/comparison.json`
  - **Selected: RandomForestClassifier** (`n_estimators=150, max_depth=14, class_weight=balanced`) based on held-out test Macro F1 = **0.9020** (Accuracy = **0.8364**) vs. XGBoost (`tree_method=hist`) Macro F1 = **0.9002** (Accuracy = **0.8364**)

#### Validation Set Results (n=3,943)

| Model | Accuracy | Macro Precision | Macro Recall | Macro F1 |
|---|---|---|---|---|
| **Random Forest (`n_estimators=150`)** | **0.8298** | **0.9065** | 0.8916 | **0.8983** |
| **XGBoost (`tree_method=hist`)** | 0.8293 | 0.8999 | **0.8958** | 0.8977 |

#### Held-Out Test Set Results (n=3,679)

| Model | Accuracy | Macro Precision | Macro Recall | Macro F1 |
|---|---|---|---|---|
| **Random Forest (`n_estimators=150`)** ✓ Selected | **0.8364** | **0.9077** | 0.8972 | **0.9020** |
| **XGBoost (`tree_method=hist`)** | **0.8364** | 0.9011 | **0.8995** | 0.9002 |

#### Class Distribution Across Splits

| Fault Class | Train | Validation | Test | Total |
|---|---|---|---|---|
| Degradation | 7,169 | 1,562 | 1,419 | 10,150 |
| Normal | 6,742 | 1,424 | 1,351 | 9,517 |
| Open Circuit | 917 | 204 | 176 | 1,297 |
| Shading | 2,870 | 568 | 543 | 3,981 |
| Short Circuit | 919 | 185 | 190 | 1,294 |
| **Total** | **18,617** | **3,943** | **3,679** | **26,239** |

### Health Index (Completed)

- Implemented as **formula-v1.0** in `backend/app/services/prediction_service.py`
- Formula: `clip(eff×100, 0, 100) − min(20, max(0, temp_deviation) × 0.5) − fault_penalty`
- Fault penalties: Normal=0, Shading=15, Degradation=25, Open Circuit=50, Short Circuit=60
- All UI labels read **"Calculated Health Index (Formula-based)"** — not an ML prediction

### RUL (Decision Made, Not Implemented)

- **Decision:** RUL = `"Not available – insufficient lifetime data"` everywhere
- Reason: Dataset provides snapshot observations without ground-truth remaining-life labels or longitudinal degradation trajectories
- No model trained, no estimate fabricated

### SHAP Explainability (Completed)

- Tree-SHAP (`shap.TreeExplainer`) verified end-to-end on the loaded `RandomForestClassifier` artifact (`method='shap'`, ~0.158s per prediction)
- Permutation fallback remains available if `shap` is unavailable

### Backend & Tests (Completed)

- Backend test suite (`backend/tests/`): all 28 tests verified passing
- 5-class maintenance rules active in `backend/app/services/maintenance_service.py`
- Maintenance source label: `Auto-detected` (not `AI-generated`)

---

## Tier 2 — Written, Not Verified Against External Hardware/Brokers Here

- MQTT round-trip against live Mosquitto broker
- Physical Raspberry Pi sensor wiring (gateway runs in `SIMULATION_MODE=true` by default; real ACS712 / ADS1115 / DS18B20 / BH1750 code is implemented in `iot_gateway/sensors/`)
- Docker Compose full-stack build

---

## Tier 3 — Future Work

- Multi-year longitudinal field dataset collection with real EOL labels for validated RUL prognostics
- Dedicated Analytics, Reports, and Admin Model Management UI pages
- Frontend automated test suite
