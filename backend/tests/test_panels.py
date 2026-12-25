PANEL_PAYLOAD = {
    "name": "Rooftop Panel 1", "serial_number": "SP-TEST-001", "manufacturer": "Acme Solar",
    "model": "AS-450", "panel_type": "Monocrystalline", "rated_power": 450,
    "installation_date": "2025-01-01", "location": "Chennai, IN",
    "latitude": 13.08, "longitude": 80.27, "orientation": "South", "tilt_angle": 15,
    "expected_lifetime": 25,
}


def test_register_panel_requires_admin(client):
    resp = client.post("/api/v1/panels", json=PANEL_PAYLOAD)
    assert resp.status_code == 401


def test_register_panel_generates_energy_dna_id(client, admin_headers):
    resp = client.post("/api/v1/panels", json=PANEL_PAYLOAD, headers=admin_headers)
    assert resp.status_code == 201
    body = resp.json()
    assert body["energy_dna_id"].startswith("SDNA-")
    assert body["serial_number"] == "SP-TEST-001"
    assert body["status"] == "ACTIVE"


def test_duplicate_serial_number_rejected(client, admin_headers):
    client.post("/api/v1/panels", json=PANEL_PAYLOAD, headers=admin_headers)
    resp = client.post("/api/v1/panels", json=PANEL_PAYLOAD, headers=admin_headers)
    assert resp.status_code == 400


def test_energy_dna_ids_are_sequential(client, admin_headers):
    r1 = client.post("/api/v1/panels", json=PANEL_PAYLOAD, headers=admin_headers).json()
    payload2 = {**PANEL_PAYLOAD, "serial_number": "SP-TEST-002", "name": "Rooftop Panel 2"}
    r2 = client.post("/api/v1/panels", json=payload2, headers=admin_headers).json()
    seq1 = int(r1["energy_dna_id"].split("-")[-1])
    seq2 = int(r2["energy_dna_id"].split("-")[-1])
    assert seq2 == seq1 + 1


def test_list_panels_on_empty_database(client, admin_headers):
    resp = client.get("/api/v1/panels", headers=admin_headers)
    assert resp.status_code == 200
    assert resp.json()["total"] == 0


def test_get_unknown_panel_returns_404(client, admin_headers):
    resp = client.get("/api/v1/panels/SDNA-2026-99999", headers=admin_headers)
    assert resp.status_code == 404


def test_invalid_rated_power_rejected(client, admin_headers):
    bad = {**PANEL_PAYLOAD, "serial_number": "SP-TEST-BAD", "rated_power": -10}
    resp = client.post("/api/v1/panels", json=bad, headers=admin_headers)
    assert resp.status_code == 422
