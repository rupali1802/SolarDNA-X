import pytest


def _create_panel(client, admin_headers, name, serial):
    resp = client.post(
        "/api/v1/panels",
        headers=admin_headers,
        json={
            "name": name,
            "serial_number": serial,
            "rated_power": 100,
            "installation_date": "2026-01-01",
        },
    )
    assert resp.status_code == 201
    return resp.json()


def test_panel_comparison_identifies_poor_string(client, admin_headers):
    s1 = _create_panel(client, admin_headers, "PV-STRING-S1", "STR-S1-001")
    s2 = _create_panel(client, admin_headers, "PV-STRING-S2", "STR-S2-001")

    # Healthy readings on PV-STRING-S1 (~90W at 900 W/m2 -> ~100% eff)
    for _ in range(3):
        client.post(
            "/api/v1/telemetry",
            json={
                "panel_id": s1["energy_dna_id"],
                "voltage": 15.0,
                "current": 6.0,
                "temperature": 42.0,
                "irradiance": 900.0,
                "source": "REAL_SENSOR",
            },
        )

    # Underperforming / shaded readings on PV-STRING-S2 (~35W at 900 W/m2 -> ~39% eff)
    for _ in range(3):
        client.post(
            "/api/v1/telemetry",
            json={
                "panel_id": s2["energy_dna_id"],
                "voltage": 14.0,
                "current": 2.5,
                "temperature": 54.0,
                "irradiance": 900.0,
                "source": "REAL_SENSOR",
            },
        )

    resp = client.get("/api/v1/analytics/panel-comparison", headers=admin_headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["compared_count"] == 2
    assert body["best_performer"]["energy_dna_id"] == s1["energy_dna_id"]
    assert body["poor_performer"]["energy_dna_id"] == s2["energy_dna_id"]
    s2_row = next(p for p in body["panels"] if p["energy_dna_id"] == s2["energy_dna_id"])
    assert s2_row["is_underperforming"] is True
    assert s2_row["performance_status"] == "POOR"
    assert s2_row["efficiency_gap_pct"] > 50.0
    assert s2_row["data_source"] == "REAL_SENSOR"
    assert s2_row["last_reading_at"] is not None
