from datetime import datetime, timedelta, timezone


def _create_panel(client, admin_headers, name, serial, rated_power=100.0):
    resp = client.post(
        "/api/v1/panels",
        headers=admin_headers,
        json={
            "name": name,
            "serial_number": serial,
            "rated_power": rated_power,
            "installation_date": "2026-01-01",
        },
    )
    assert resp.status_code == 201
    return resp.json()


def test_energy_loss_unavailable_when_no_history(client, admin_headers):
    _create_panel(client, admin_headers, "PV-STRING-S1", "S1-EMPTY-01")
    resp = client.get("/api/v1/analytics/energy-loss", headers=admin_headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["available"] is False
    assert body["total_estimated_loss_wh"] is None
    assert body["string_summaries"]["PV-STRING-S1"]["available"] is False
    assert body["string_summaries"]["PV-STRING-S2"]["available"] is False
    assert body["methodology"]["is_direct_measurement"] is False


def test_energy_loss_estimation_strings_trends_and_fault_highlight(client, admin_headers):
    s1 = _create_panel(client, admin_headers, "PV-STRING-S1", "S1-001", rated_power=100.0)
    s2 = _create_panel(client, admin_headers, "PV-STRING-S2", "S2-001", rated_power=100.0)

    base = datetime(2026, 2, 1, 10, 0, 0, tzinfo=timezone.utc)
    # 3 readings at 15-min steps (two 0.25h intervals = 0.5h total)
    # S1: Healthy near 95W at G=1000, T=35C (expected = 100*(1 - 0.004*10) = 96W -> tiny loss)
    for i in range(3):
        ts = (base + timedelta(minutes=15 * i)).isoformat()
        client.post(
            "/api/v1/telemetry",
            json={
                "panel_id": s1["energy_dna_id"],
                "timestamp": ts,
                "voltage": 19.0,
                "current": 5.0,
                "temperature": 35.0,
                "irradiance": 1000.0,
                "source": "REAL_SENSOR",
            },
        )

    # S2: Short Circuit fault ~1W at G=1000, T=35C (expected 96W -> ~95W deficit * 0.5h = ~47.5 Wh loss)
    for i in range(3):
        ts = (base + timedelta(minutes=15 * i)).isoformat()
        client.post(
            "/api/v1/telemetry",
            json={
                "panel_id": s2["energy_dna_id"],
                "timestamp": ts,
                "voltage": 0.2,
                "current": 5.0,
                "temperature": 35.0,
                "irradiance": 1000.0,
                "source": "REAL_SENSOR",
            },
        )

    resp = client.get("/api/v1/analytics/energy-loss", headers=admin_headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["available"] is True
    assert body["is_estimated"] is True
    assert body["total_estimated_loss_wh"] > 40.0
    assert body["total_estimated_loss_kwh"] == round(body["total_estimated_loss_wh"] / 1000.0, 4)

    s1_sum = body["string_summaries"]["PV-STRING-S1"]
    s2_sum = body["string_summaries"]["PV-STRING-S2"]
    assert s1_sum["available"] is True
    assert s2_sum["available"] is True
    assert s2_sum["estimated_loss_wh"] > s1_sum["estimated_loss_wh"]
    assert any(f["is_significant"] for f in body["significant_fault_losses"])

    # Daily, weekly, and monthly trend series populated
    assert len(body["trends"]["daily"]) == 1
    assert len(body["trends"]["weekly"]) == 1
    assert len(body["trends"]["monthly"]) == 1


def test_energy_loss_reports_simulation_data_source(client, admin_headers):
    panel = _create_panel(client, admin_headers, "Simulation Panel", "SIM-001", rated_power=100.0)
    base = datetime(2026, 2, 1, 10, 0, 0, tzinfo=timezone.utc)
    for i in range(2):
        response = client.post(
            "/api/v1/telemetry",
            json={
                "panel_id": panel["energy_dna_id"],
                "timestamp": (base + timedelta(minutes=5 * i)).isoformat(),
                "voltage": 18.0,
                "current": 2.0,
                "temperature": 35.0,
                "irradiance": 800.0,
                "source": "SIMULATION",
            },
        )
        assert response.status_code == 200

    response = client.get("/api/v1/analytics/energy-loss", headers=admin_headers)
    assert response.status_code == 200
    body = response.json()

    assert body["available"] is True
    assert body["data_sources"] == ["SIMULATION"]
    assert body["panel_summaries"][0]["data_sources"] == ["SIMULATION"]
