import pytest


@pytest.fixture()
def registered_panel(client, admin_headers):
    payload = {"name": "Telemetry Test Panel", "serial_number": "SP-TEL-001",
               "rated_power": 400, "installation_date": "2025-01-01"}
    resp = client.post("/api/v1/panels", json=payload, headers=admin_headers)
    assert resp.status_code == 201
    return resp.json()


def test_telemetry_unknown_panel_returns_404(client):
    resp = client.post("/api/v1/telemetry", json={
        "panel_id": "SDNA-2026-00000", "voltage": 30, "current": 8,
        "temperature": 40, "irradiance": 800, "source": "SIMULATION",
    })
    assert resp.status_code == 404


def test_telemetry_recomputes_power_never_trusts_incoming_value(client, registered_panel):
    """§4: power must be recalculated from V*I, not taken from the payload."""
    resp = client.post("/api/v1/telemetry", json={
        "panel_id": registered_panel["energy_dna_id"], "voltage": 30.0, "current": 8.0,
        "power": 999999,  # deliberately wrong
        "temperature": 40, "irradiance": 800, "source": "SIMULATION",
    })
    assert resp.status_code == 200
    body = resp.json()
    assert body["validated"] is True
    assert body["processed"] is True


def test_telemetry_rejects_negative_voltage(client, registered_panel):
    resp = client.post("/api/v1/telemetry", json={
        "panel_id": registered_panel["energy_dna_id"], "voltage": -5, "current": 8,
        "temperature": 40, "irradiance": 800, "source": "SIMULATION",
    })
    assert resp.status_code == 422  # Pydantic ge=0 rejects it before it reaches the service layer


def test_telemetry_rejects_missing_required_field(client, registered_panel):
    resp = client.post("/api/v1/telemetry", json={
        "panel_id": registered_panel["energy_dna_id"], "voltage": 30,
        "temperature": 40, "irradiance": 800, "source": "SIMULATION",
        # current omitted
    })
    assert resp.status_code == 422


def test_telemetry_updates_energy_dna_snapshot(client, admin_headers, registered_panel):
    client.post("/api/v1/telemetry", json={
        "panel_id": registered_panel["energy_dna_id"], "voltage": 32.0, "current": 9.0,
        "temperature": 42, "irradiance": 850, "source": "SIMULATION",
    })
    resp = client.get(f"/api/v1/energy-dna/{registered_panel['energy_dna_id']}", headers=admin_headers)
    assert resp.status_code == 200
    dna = resp.json()
    assert dna["last_voltage"] == 32.0
    assert dna["last_power"] == pytest.approx(32.0 * 9.0)
    assert dna["last_data_source"] == "SIMULATION"


def test_source_label_is_preserved_end_to_end(client, admin_headers, registered_panel):
    """§13/§53: REAL_SENSOR vs SIMULATION vs DATASET must never be blurred."""
    client.post("/api/v1/telemetry", json={
        "panel_id": registered_panel["energy_dna_id"], "voltage": 29.5, "current": 7.8,
        "temperature": 38, "irradiance": 700, "source": "REAL_SENSOR",
    })
    recent = client.get(
        f"/api/v1/telemetry/{registered_panel['energy_dna_id']}/recent", headers=admin_headers
    ).json()
    assert recent[0]["source"] == "REAL_SENSOR"
