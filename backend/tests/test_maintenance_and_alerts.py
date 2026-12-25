import pytest


@pytest.fixture()
def panel(client, admin_headers):
    payload = {"name": "Maintenance Test Panel", "serial_number": "SP-MAINT-001",
               "rated_power": 400, "installation_date": "2025-01-01"}
    return client.post("/api/v1/panels", json=payload, headers=admin_headers).json()


def test_manual_maintenance_record_lifecycle(client, admin_headers, panel):
    create_resp = client.post("/api/v1/maintenance", headers=admin_headers, json={
        "panel_id": panel["id"], "issue": "Visible dust buildup", "recommendation": "Clean panel surface",
        "priority": "LOW",
    })
    assert create_resp.status_code == 201
    record = create_resp.json()
    assert record["status"] == "OPEN"
    assert record["auto_generated"] is False

    update_resp = client.patch(f"/api/v1/maintenance/{record['id']}", headers=admin_headers,
                                json={"status": "RESOLVED"})
    assert update_resp.status_code == 200
    assert update_resp.json()["status"] == "RESOLVED"
    assert update_resp.json()["resolved_at"] is not None


def test_maintenance_for_unknown_panel_returns_404(client, admin_headers):
    resp = client.post("/api/v1/maintenance", headers=admin_headers, json={
        "panel_id": 999999, "issue": "x", "recommendation": "y", "priority": "LOW",
    })
    assert resp.status_code == 404


def test_alerts_list_requires_auth(client):
    resp = client.get("/api/v1/alerts")
    assert resp.status_code == 401


def test_alerts_list_on_empty_database(client, admin_headers):
    resp = client.get("/api/v1/alerts", headers=admin_headers)
    assert resp.status_code == 200
    assert resp.json() == []


def test_acknowledge_unknown_alert_returns_404(client, admin_headers):
    resp = client.patch("/api/v1/alerts/999999/acknowledge", headers=admin_headers)
    assert resp.status_code == 404


def test_high_temperature_reading_creates_alert(client, admin_headers, panel):
    client.post("/api/v1/telemetry", json={
        "panel_id": panel["energy_dna_id"], "voltage": 30, "current": 8,
        "temperature": 90,  # above TEMP_HIGH_THRESHOLD_C default (65)
        "irradiance": 800, "source": "SIMULATION",
    })
    resp = client.get("/api/v1/alerts", headers=admin_headers, params={"panel_id": panel["id"]})
    assert resp.status_code == 200
    alerts = resp.json()
    assert any(a["alert_type"] == "HIGH_TEMPERATURE" for a in alerts)


def test_historical_alert_uses_current_panel_name(client, admin_headers, panel):
    client.post("/api/v1/telemetry", json={
        "panel_id": panel["energy_dna_id"], "voltage": 30, "current": 8,
        "temperature": 90, "irradiance": 800, "source": "SIMULATION",
    })
    client.patch(
        f"/api/v1/panels/{panel['energy_dna_id']}",
        json={"name": "PV Module 999"},
        headers=admin_headers,
    )

    alerts_resp = client.get(
        "/api/v1/alerts", headers=admin_headers, params={"panel_id": panel["id"]}
    )
    temperature_alert = next(
        alert for alert in alerts_resp.json() if alert["alert_type"] == "HIGH_TEMPERATURE"
    )
    assert temperature_alert["message"].startswith("PV Module 999 temperature reached")

    summary_resp = client.get("/api/v1/analytics/dashboard-summary", headers=admin_headers)
    summary_alert = next(
        alert for alert in summary_resp.json()["recent_alerts"]
        if alert["id"] == temperature_alert["id"]
    )
    assert summary_alert["message"] == temperature_alert["message"]

    summary_sms = next(
        log for log in summary_resp.json()["sms_summary"]["recent_sms"]
        if log["panel_id"] == panel["id"]
    )
    assert summary_sms["panel_name"] == "PV Module 999"
    assert panel["name"] in summary_sms["message_body"]
    assert "PV Module 999" in summary_sms["display_message_body"]
    assert panel["name"] not in summary_sms["display_message_body"]
