# Architecture notes

## Data flow (one telemetry reading, start to finish)

```
Raspberry Pi reads sensors (or SIMULATION_MODE generates a reading)
  -> builds payload {panel_id, timestamp, voltage, current, temperature, irradiance, source}
  -> sends via MQTT (solardna/panels/{panel_id}/telemetry) or REST (POST /api/v1/telemetry)
  -> both transports call the SAME app/services/telemetry_service.ingest_reading()

ingest_reading():
  1. look up the panel by Energy DNA ID (404 if unknown)
  2. compute power = voltage x current (never trust an incoming power field)
  3. validate (app/ml/preprocessing.py) -- range checks, negative values, missing fields
  4. store the RAW sensor_readings row regardless of validity (never lost)
  5. if valid: feature-engineer (app/ml/feature_engineering.py) and store a
     processed_readings row
  6. update the panel's energy_dna snapshot (latest voltage/current/power/...)
  7. if a model is available: run health/fault/RUL predictions
     (app/services/prediction_service.py -> app/ml/model_loader.py,
     explained via app/ml/xai.py), store each prediction + explanation
  8. evaluate alert rules (app/services/alert_service.py) against the
     reading + predictions, create Alert rows as needed
  9. run the maintenance recommendation engine
     (app/services/maintenance_service.py) if a fault/critical-health
     condition is present
  10. commit everything in one transaction
  11. the API layer broadcasts the updated state over WebSocket
      (/ws/panels/{energy_dna_id}) so the dashboard updates live
```

## Why MQTT and REST behave identically

`app/api/telemetry.py` (REST) and `app/mqtt/client.py` (MQTT) are both
thin adapters that parse a `TelemetryIn` payload and call
`telemetry_service.ingest_reading()`. Neither contains any business
logic itself. This is what makes "switch transport without changing the
rest of the application" (spec, Communication section) actually true
rather than aspirational -- there's only one pipeline.

## Energy DNA design

`energy_dna` is a **current-state snapshot**, one row per panel
(1:1 with `solar_panels`). It is updated in place on every reading --
never overwritten wholesale -- while the actual lifecycle *history*
lives in the tables it's derived from:

| History of... | Lives in |
|---|---|
| Every raw reading | `sensor_readings` |
| Every processed reading | `processed_readings` |
| Every health prediction | `health_predictions` |
| Every fault prediction | `fault_predictions` |
| Every RUL prediction | `rul_predictions` |
| Every maintenance action | `maintenance_records` |
| Every alert | `alerts` |

`app/services/energy_dna_service.build_timeline()` merges these into the
single chronological feed the frontend's History tab renders. This
satisfies "maintain lifecycle history" (spec §16) without duplicating
that history inside `energy_dna` itself.

## Training Dataset & Model Pipeline

Training uses `data/raw/pv_lifecycle_prototype-v7.csv` (26,239 rows), prepared into
`data/processed/pv_lifecycle_telemetry.csv` by `scripts/prepare_pv_dataset.py`.
`scripts/train_fault.py` trains both `RandomForestClassifier` and `XGBClassifier`
against the five fault labels (`Normal`, `Degradation`, `Open Circuit`,
`Shading`, `Short Circuit`) using the dataset's `train` (18,617 rows),
`validation` (3,943 rows), and `test` (3,679 rows) splits, and selects the best
model on held-out test Macro F1-score. Health Index uses a transparent formula
(`formula-v1.0`), while ML health and RUL models remain omitted until labeled
ground-truth health and longitudinal end-of-life datasets are available.

## Model serving

Models are trained **offline** by `scripts/train_*.py` and saved to
`ml_models/{health,fault,rul}/model.joblib` + `metadata.json`.
`app/ml/model_loader.py` loads them once at API startup
(`ModelRegistry`, a module-level singleton) -- there is no training
logic anywhere in the request path. If a model file is missing, the
corresponding prediction is skipped (returns `null`), never fabricated.

## Explainability fallback

`app/ml/xai.py` prefers real SHAP (`shap.TreeExplainer`) whenever the
`shap` package is importable. If it isn't (e.g. this build sandbox, or
a constrained deployment), it automatically falls back to a permutation
/occlusion-based local attribution method -- for each feature, measure
how much the prediction moves when that feature alone is reset to its
training-population median. Both paths return the same shape, and the
response always states which one (`"method": "shap"` or
`"permutation_fallback"`) produced the explanation, so the frontend and
anyone reading the API response can tell the difference -- never
presented as equivalent to real SHAP when it isn't.

## Auth

JWT (PyJWT), `sub`=user id, `role`=ADMIN|OPERATOR embedded in the token.
`app/api/deps.py` provides `require_admin` / `require_operator_or_admin`
FastAPI dependencies used on every protected route. Passwords are hashed
with bcrypt via passlib.
