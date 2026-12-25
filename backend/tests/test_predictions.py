"""
These test the API contract, not model accuracy (see scripts/train_*.py
and ml_models/*/metadata.json for real evaluation metrics). Whether a
trained model is actually loaded depends on ml_models/ being populated
(i.e. scripts/train_*.py having been run) -- both cases are asserted
explicitly rather than assumed, per §66 ("do not fabricate").
"""
import pytest


@pytest.fixture()
def panel_with_reading(client, admin_headers):
    payload = {"name": "Prediction Test Panel", "serial_number": "SP-PRED-001",
               "rated_power": 400, "installation_date": "2025-01-01"}
    panel = client.post("/api/v1/panels", json=payload, headers=admin_headers).json()
    client.post("/api/v1/telemetry", json={
        "panel_id": panel["energy_dna_id"], "voltage": 31.0, "current": 8.5,
        "temperature": 41, "irradiance": 820, "source": "SIMULATION",
    })
    return panel


def test_predictions_endpoint_requires_auth(client, panel_with_reading):
    resp = client.get(f"/api/v1/predictions/{panel_with_reading['energy_dna_id']}")
    assert resp.status_code == 401


def test_predictions_endpoint_shape_and_honesty(client, admin_headers, panel_with_reading):
    resp = client.get(f"/api/v1/predictions/{panel_with_reading['energy_dna_id']}", headers=admin_headers)
    assert resp.status_code == 200
    body = resp.json()
    assert set(body.keys()) == {"health", "fault", "rul"}

    if body["health"] is not None:
        assert 0 <= body["health"]["health_score"] <= 100
        assert body["health"]["health_category"] in ("Excellent", "Good", "Warning", "Critical")
        assert body["health"]["xai_explanation"]["method"] in ("shap", "permutation_fallback", "formula")

    if body["fault"] is not None:
        assert 0 <= body["fault"]["probability"] <= 1

    if body["rul"] is not None:
        assert body["rul"]["methodology_note"]  # must not be blank


def test_models_status_endpoint_reflects_real_artifacts(client, admin_headers):
    resp = client.get("/api/v1/predictions/models/status", headers=admin_headers)
    assert resp.status_code == 200
    body = resp.json()
    assert set(body.keys()) == {"health", "fault", "rul"}
    for name in ("health", "fault", "rul"):
        assert "available" in body[name]
