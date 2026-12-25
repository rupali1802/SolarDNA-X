import pytest


@pytest.fixture()
def sms_panel(client, admin_headers):
    payload = {
        "name": "SMS String S1",
        "serial_number": "SP-SMS-001",
        "rated_power": 400,
        "installation_date": "2025-01-01",
    }
    return client.post("/api/v1/panels", json=payload, headers=admin_headers).json()


def test_sms_settings_validation_and_persistence(client, admin_headers):
    bad = client.put(
        "/api/v1/alerts/sms/settings",
        headers=admin_headers,
        json={"mobile_number": "123", "is_enabled": True},
    )
    assert bad.status_code == 422

    resp = client.put(
        "/api/v1/alerts/sms/settings",
        headers=admin_headers,
        json={
            "mobile_number": "+91 98765-43210",
            "is_enabled": True,
            "notify_on_warning": True,
            "notify_on_critical": True,
            "warning_cooldown_minutes": 30,
            "critical_cooldown_minutes": 10,
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["mobile_number"] == "+919876543210"
    assert body["is_enabled"] is True
    assert body["warning_cooldown_minutes"] == 30
    assert body["critical_cooldown_minutes"] == 10


def test_sms_alert_sent_with_details_and_cooldown_prevents_duplicates(client, admin_headers, sms_panel):
    # Register recipient mobile number
    client.put(
        "/api/v1/alerts/sms/settings",
        headers=admin_headers,
        json={
            "mobile_number": "+919876543210",
            "is_enabled": True,
            "notify_on_warning": True,
            "notify_on_critical": True,
            "warning_cooldown_minutes": 30,
            "critical_cooldown_minutes": 10,
        },
    )

    # First overheating reading -> sends SMS notification with panel ID, severity, issue, timestamp
    r1 = client.post(
        "/api/v1/telemetry",
        json={
            "panel_id": sms_panel["energy_dna_id"],
            "voltage": 32.0,
            "current": 8.0,
            "temperature": 88.0,  # > 65.0C threshold -> HIGH_TEMPERATURE (WARNING)
            "irradiance": 850.0,
            "source": "REAL_SENSOR",
        },
    )
    assert r1.status_code == 200
    assert "HIGH_TEMPERATURE" in r1.json()["alerts_created"]

    logs_resp = client.get("/api/v1/alerts/sms/logs", headers=admin_headers)
    assert logs_resp.status_code == 200
    logs = logs_resp.json()["logs"]
    temp_logs = [l for l in logs if l["alert_type"] == "HIGH_TEMPERATURE"]
    assert len(temp_logs) == 1
    assert temp_logs[0]["status"] == "SIMULATED"
    assert temp_logs[0]["severity"] == "WARNING"
    assert sms_panel["energy_dna_id"] in temp_logs[0]["message_body"]
    assert "High Temperature" in temp_logs[0]["message_body"]
    assert "UTC" in temp_logs[0]["message_body"]

    # Second identical overheating reading immediately -> suppressed by cooldown
    r2 = client.post(
        "/api/v1/telemetry",
        json={
            "panel_id": sms_panel["energy_dna_id"],
            "voltage": 32.0,
            "current": 8.0,
            "temperature": 91.0,
            "irradiance": 850.0,
            "source": "REAL_SENSOR",
        },
    )
    assert r2.status_code == 200
    logs_after = client.get("/api/v1/alerts/sms/logs", headers=admin_headers).json()
    temp_logs_after = [l for l in logs_after["logs"] if l["alert_type"] == "HIGH_TEMPERATURE"]
    statuses = [l["status"] for l in temp_logs_after]
    assert "SIMULATED" in statuses
    assert "SUPPRESSED_COOLDOWN" in statuses
    assert logs_after["counts"]["SUPPRESSED_COOLDOWN"] >= 1


def test_sms_triggers_on_power_drop_and_critical_conditions_and_test_endpoint(client, admin_headers, sms_panel):
    client.put(
        "/api/v1/alerts/sms/settings",
        headers=admin_headers,
        json={"mobile_number": "+919876543210", "is_enabled": True},
    )

    # Normal baseline reading
    client.post(
        "/api/v1/telemetry",
        json={
            "panel_id": sms_panel["energy_dna_id"],
            "voltage": 35.0,
            "current": 10.0,
            "temperature": 42.0,
            "irradiance": 900.0,
            "source": "REAL_SENSOR",
        },
    )

    # Sudden >30% power drop -> POWER_DROP alert + SMS
    r_drop = client.post(
        "/api/v1/telemetry",
        json={
            "panel_id": sms_panel["energy_dna_id"],
            "voltage": 18.0,
            "current": 3.0,
            "temperature": 44.0,
            "irradiance": 900.0,
            "source": "REAL_SENSOR",
        },
    )
    assert r_drop.status_code == 200
    assert "POWER_DROP" in r_drop.json()["alerts_created"]

    # Manual test SMS
    test_resp = client.post(
        "/api/v1/alerts/sms/test",
        headers=admin_headers,
        json={"severity": "CRITICAL"},
    )
    assert test_resp.status_code == 200
    assert test_resp.json()["status"] == "SIMULATED"
    assert test_resp.json()["severity"] == "CRITICAL"

    # Dashboard summary includes sms_summary
    dash = client.get("/api/v1/analytics/dashboard-summary", headers=admin_headers)
    assert dash.status_code == 200
    assert "sms_summary" in dash.json()
    assert dash.json()["sms_summary"]["counts"]["dispatched"] >= 2


def test_sms_auto_routes_to_registered_admin_account_phone(client, admin_headers, admin_user, sms_panel):
    # Register phone directly on the Admin user account
    up = client.patch(
        f"/api/v1/users/{admin_user.id}/phone",
        headers=admin_headers,
        json={"phone_number": "+919123456789"},
    )
    assert up.status_code == 200
    assert up.json()["phone_number"] == "+919123456789"

    # Trigger alert without manually setting sms_settings.mobile_number
    r = client.post(
        "/api/v1/telemetry",
        json={
            "panel_id": sms_panel["energy_dna_id"],
            "voltage": 31.0,
            "current": 9.0,
            "temperature": 92.0,
            "irradiance": 850.0,
            "source": "REAL_SENSOR",
        },
    )
    assert r.status_code == 200
    logs = client.get("/api/v1/alerts/sms/logs", headers=admin_headers).json()
    assert "+919123456789" in logs["settings"]["effective_recipients"]
    assert any(l["recipient_number"] == "+919123456789" and l["status"] == "SIMULATED" for l in logs["logs"])
