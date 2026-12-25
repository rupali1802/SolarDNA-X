"""
Physics-based Energy Loss Estimation service.

Computes ESTIMATED energy generation loss (Wh / kWh) by comparing actual
measured power against expected output under comparable irradiance and module
temperature conditions.

Strictly follows anti-fabrication rules:
  - Never invents missing reference data; returns available=False with an
    explicit unavailability reason when required telemetry/ratings are absent.
  - Every output is explicitly marked as an estimation (formula-derived), never
    presented as a directly measured energy-loss sensor value.
"""
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from app.models.panel import SolarPanel, PanelStatus
from app.models.prediction import FaultPrediction
from app.models.telemetry import SensorReading


TEMP_COEFF_PER_C = -0.004  # crystalline-silicon power temperature coefficient (-0.4% / C)
STC_IRRADIANCE_WM2 = 1000.0
STC_TEMP_C = 25.0
MAX_INTERVAL_HOURS = 0.25  # cap inter-reading integration window at 15 min to prevent gap inflation
SIGNIFICANT_LOSS_PCT = 10.0  # highlight fault classes contributing >=10% of total estimated loss


FORMULA_DOCUMENTATION = {
    "is_direct_measurement": False,
    "label": "Estimated Energy Loss (Physics Formula — Not Directly Measured)",
    "expected_power_formula": (
        "P_expected(t) = max(0, P_rated * (max(G(t), 0) / 1000) * clamp(1 + (-0.004) * (T_mod(t) - 25), 0.5, 1.15))"
    ),
    "power_loss_formula": "Delta_P(t) = max(0, P_expected(t) - P_actual(t))",
    "energy_integration_formula": (
        "Delta_E_Wh = sum(Delta_P(t_i) * min((t_i - t_{i-1})_hours, 0.25)),  Delta_E_kWh = Delta_E_Wh / 1000"
    ),
    "assumptions": [
        "Uses crystalline-silicon thermal coefficient gamma = -0.004 / degC relative to STC (1000 W/m^2, 25 degC).",
        "Requires at least 2 valid historical readings with non-null power, irradiance, temperature, and panel rated_power > 0.",
        "Integration intervals between consecutive readings are capped at 15 minutes (0.25 h) so communication outages do not fabricate losses.",
        "Zero-loss estimation is returned when irradiance <= 0; missing reference panels or data are marked 'Unavailable'.",
    ],
}


def _to_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def estimate_expected_power_w(rated_power_w: float, irradiance_wm2: float, temperature_c: float) -> float:
    if rated_power_w <= 0 or irradiance_wm2 <= 0:
        return 0.0
    thermal_factor = max(0.5, min(1.15, 1.0 + TEMP_COEFF_PER_C * (temperature_c - STC_TEMP_C)))
    return max(0.0, rated_power_w * (irradiance_wm2 / STC_IRRADIANCE_WM2) * thermal_factor)


def _match_fault_for_timestamp(
    faults: List[FaultPrediction], ts: datetime
) -> Tuple[str, Optional[str]]:
    """Find the closest fault prediction at or just after the reading timestamp."""
    if not faults:
        return "Unclassified", None
    best_fault = None
    best_diff = None
    for f in faults:
        ft = _to_utc(f.created_at) if f.created_at else None
        if ft is None:
            continue
        diff = abs((ft - ts).total_seconds())
        if best_diff is None or diff < best_diff:
            best_diff = diff
            best_fault = f
    if best_fault is None:
        return "Unclassified", None
    return best_fault.fault_class, best_fault.severity


def _estimate_panel_loss(db: Session, panel: Optional[SolarPanel], target_label: str) -> Dict[str, Any]:
    if panel is None:
        return {
            "label": target_label,
            "panel_id": None,
            "energy_dna_id": None,
            "available": False,
            "unavailable_reason": f"{target_label} is not registered in the system.",
            "is_estimated": True,
            "reading_count": 0,
            "interval_count": 0,
            "actual_energy_wh": None,
            "expected_energy_wh": None,
            "estimated_loss_wh": None,
            "estimated_loss_kwh": None,
            "loss_pct": None,
            "primary_loss_fault": None,
            "fault_breakdown": [],
            "daily": [],
            "weekly": [],
            "monthly": [],
        }

    if not panel.rated_power or panel.rated_power <= 0:
        return {
            "label": target_label,
            "panel_id": panel.id,
            "energy_dna_id": panel.energy_dna_id,
            "panel_name": panel.name.strip(),
            "available": False,
            "unavailable_reason": "Panel rated_power reference is missing or zero.",
            "data_sources": [],
            "is_estimated": True,
            "reading_count": 0,
            "interval_count": 0,
            "actual_energy_wh": None,
            "expected_energy_wh": None,
            "estimated_loss_wh": None,
            "estimated_loss_kwh": None,
            "loss_pct": None,
            "primary_loss_fault": None,
            "fault_breakdown": [],
            "daily": [],
            "weekly": [],
            "monthly": [],
        }

    readings = (
        db.query(SensorReading)
        .filter(
            SensorReading.panel_id == panel.id,
            SensorReading.power.isnot(None),
            SensorReading.irradiance.isnot(None),
            SensorReading.temperature.isnot(None),
        )
        .order_by(SensorReading.timestamp.asc(), SensorReading.id.asc())
        .all()
    )
    data_sources = sorted({reading.source.value for reading in readings})

    if len(readings) < 2:
        return {
            "label": target_label,
            "panel_id": panel.id,
            "energy_dna_id": panel.energy_dna_id,
            "panel_name": panel.name.strip(),
            "available": False,
            "unavailable_reason": (
                f"Insufficient historical reference readings ({len(readings)} recorded; need at least 2 timestamped readings)."
            ),
            "data_sources": data_sources,
            "is_estimated": True,
            "reading_count": len(readings),
            "interval_count": 0,
            "actual_energy_wh": None,
            "expected_energy_wh": None,
            "estimated_loss_wh": None,
            "estimated_loss_kwh": None,
            "loss_pct": None,
            "primary_loss_fault": None,
            "fault_breakdown": [],
            "daily": [],
            "weekly": [],
            "monthly": [],
        }

    faults = (
        db.query(FaultPrediction)
        .filter(FaultPrediction.panel_id == panel.id)
        .order_by(FaultPrediction.created_at.asc(), FaultPrediction.id.asc())
        .all()
    )

    # When telemetry rows were seeded with historical timestamps while FaultPrediction.created_at
    # is ingestion time, align 1:1 by chronological index if counts match.
    indexed_align = len(faults) == len(readings)

    actual_wh_total = 0.0
    expected_wh_total = 0.0
    loss_wh_total = 0.0
    valid_intervals = 0

    daily_map: Dict[str, Dict[str, float]] = defaultdict(lambda: {"actual_wh": 0.0, "expected_wh": 0.0, "loss_wh": 0.0})
    weekly_map: Dict[str, Dict[str, float]] = defaultdict(lambda: {"actual_wh": 0.0, "expected_wh": 0.0, "loss_wh": 0.0})
    monthly_map: Dict[str, Dict[str, float]] = defaultdict(lambda: {"actual_wh": 0.0, "expected_wh": 0.0, "loss_wh": 0.0})
    fault_map: Dict[str, Dict[str, Any]] = defaultdict(lambda: {"loss_wh": 0.0, "intervals": 0})

    for idx in range(1, len(readings)):
        prev_r = readings[idx - 1]
        curr_r = readings[idx]
        t_prev = _to_utc(prev_r.timestamp)
        t_curr = _to_utc(curr_r.timestamp)
        dt_hours = (t_curr - t_prev).total_seconds() / 3600.0
        if dt_hours <= 0:
            continue
        dt_hours = min(dt_hours, MAX_INTERVAL_HOURS)
        valid_intervals += 1

        actual_w = max(0.0, float(curr_r.power))
        expected_w = estimate_expected_power_w(float(panel.rated_power), float(curr_r.irradiance), float(curr_r.temperature))
        loss_w = max(0.0, expected_w - actual_w)

        a_wh = actual_w * dt_hours
        e_wh = expected_w * dt_hours
        l_wh = loss_w * dt_hours

        actual_wh_total += a_wh
        expected_wh_total += e_wh
        loss_wh_total += l_wh

        day_key = t_curr.strftime("%Y-%m-%d")
        iso = t_curr.isocalendar()
        week_key = f"{iso.year}-W{iso.week:02d}"
        month_key = t_curr.strftime("%Y-%m")

        for bucket_map, key in ((daily_map, day_key), (weekly_map, week_key), (monthly_map, month_key)):
            bucket_map[key]["actual_wh"] += a_wh
            bucket_map[key]["expected_wh"] += e_wh
            bucket_map[key]["loss_wh"] += l_wh

        if indexed_align:
            f_class = faults[idx].fault_class
        else:
            f_class, _ = _match_fault_for_timestamp(faults, t_curr)
        fault_map[f_class]["loss_wh"] += l_wh
        fault_map[f_class]["intervals"] += 1

    if valid_intervals == 0:
        return {
            "label": target_label,
            "panel_id": panel.id,
            "energy_dna_id": panel.energy_dna_id,
            "panel_name": panel.name.strip(),
            "available": False,
            "unavailable_reason": "Timestamps lack positive time intervals for Wh integration.",
            "data_sources": data_sources,
            "is_estimated": True,
            "reading_count": len(readings),
            "interval_count": 0,
            "actual_energy_wh": None,
            "expected_energy_wh": None,
            "estimated_loss_wh": None,
            "estimated_loss_kwh": None,
            "loss_pct": None,
            "primary_loss_fault": None,
            "fault_breakdown": [],
            "daily": [],
            "weekly": [],
            "monthly": [],
        }

    def _serialize_buckets(bmap: Dict[str, Dict[str, float]]) -> List[Dict[str, Any]]:
        out = []
        for k in sorted(bmap.keys()):
            v = bmap[k]
            out.append({
                "period": k,
                "actual_wh": round(v["actual_wh"], 2),
                "expected_wh": round(v["expected_wh"], 2),
                "loss_wh": round(v["loss_wh"], 2),
                "loss_kwh": round(v["loss_wh"] / 1000.0, 4),
            })
        return out

    fault_breakdown = []
    for f_name, f_stats in fault_map.items():
        share_pct = (f_stats["loss_wh"] / loss_wh_total * 100.0) if loss_wh_total > 0 else 0.0
        is_significant = f_name != "Normal" and share_pct >= SIGNIFICANT_LOSS_PCT and f_stats["loss_wh"] > 0
        fault_breakdown.append({
            "fault_class": f_name,
            "loss_wh": round(f_stats["loss_wh"], 2),
            "loss_kwh": round(f_stats["loss_wh"] / 1000.0, 4),
            "share_pct": round(share_pct, 1),
            "intervals": f_stats["intervals"],
            "is_significant": is_significant,
        })
    fault_breakdown.sort(key=lambda r: r["loss_wh"], reverse=True)

    non_normal_faults = [f for f in fault_breakdown if f["fault_class"] != "Normal" and f["loss_wh"] > 0]
    primary_fault = non_normal_faults[0]["fault_class"] if non_normal_faults else None
    loss_pct = (loss_wh_total / expected_wh_total * 100.0) if expected_wh_total > 0 else 0.0

    return {
        "label": target_label,
        "panel_id": panel.id,
        "energy_dna_id": panel.energy_dna_id,
        "panel_name": panel.name.strip(),
        "available": True,
        "unavailable_reason": None,
        "data_sources": data_sources,
        "is_estimated": True,
        "reading_count": len(readings),
        "interval_count": valid_intervals,
        "actual_energy_wh": round(actual_wh_total, 2),
        "expected_energy_wh": round(expected_wh_total, 2),
        "estimated_loss_wh": round(loss_wh_total, 2),
        "estimated_loss_kwh": round(loss_wh_total / 1000.0, 4),
        "loss_pct": round(loss_pct, 1),
        "primary_loss_fault": primary_fault,
        "fault_breakdown": fault_breakdown,
        "daily": _serialize_buckets(daily_map),
        "weekly": _serialize_buckets(weekly_map),
        "monthly": _serialize_buckets(monthly_map),
    }


def _find_panel_by_tag(panels: List[SolarPanel], tag: str) -> Optional[SolarPanel]:
    tag_upper = tag.upper()
    for p in panels:
        if (p.energy_dna_id or "").upper() == tag_upper or p.name.strip().upper() == tag_upper:
            return p
    return None


def compute_energy_loss_report(db: Session, panel_id: Optional[int] = None) -> Dict[str, Any]:
    all_panels = (
        db.query(SolarPanel)
        .filter(SolarPanel.status != PanelStatus.DECOMMISSIONED)
        .order_by(SolarPanel.id.asc())
        .all()
    )

    target_panels = [p for p in all_panels if p.id == panel_id] if panel_id else all_panels
    panel_summaries = [_estimate_panel_loss(db, p, p.name.strip()) for p in target_panels]

    # Dedicated PV-STRING-S1 and PV-STRING-S2 summaries (never fabricated if absent)
    s1_panel = _find_panel_by_tag(all_panels, "PV-STRING-S1")
    s2_panel = _find_panel_by_tag(all_panels, "PV-STRING-S2")
    string_summaries = {
        "PV-STRING-S1": _estimate_panel_loss(db, s1_panel, "PV-STRING-S1"),
        "PV-STRING-S2": _estimate_panel_loss(db, s2_panel, "PV-STRING-S2"),
    }

    available_panels = [ps for ps in panel_summaries if ps["available"]]
    if not available_panels:
        return {
            "available": False,
            "unavailable_reason": "No panel has sufficient historical telemetry (need >= 2 readings with power, irradiance, and temperature).",
            "data_sources": sorted({
                source
                for panel_summary in panel_summaries
                for source in panel_summary.get("data_sources", [])
            }),
            "is_estimated": True,
            "total_actual_wh": None,
            "total_expected_wh": None,
            "total_estimated_loss_wh": None,
            "total_estimated_loss_kwh": None,
            "overall_loss_pct": None,
            "significant_fault_losses": [],
            "string_summaries": string_summaries,
            "panel_summaries": panel_summaries,
            "trends": {"daily": [], "weekly": [], "monthly": []},
            "methodology": FORMULA_DOCUMENTATION,
        }

    total_actual = sum(p["actual_energy_wh"] for p in available_panels)
    total_expected = sum(p["expected_energy_wh"] for p in available_panels)
    total_loss = sum(p["estimated_loss_wh"] for p in available_panels)
    overall_pct = (total_loss / total_expected * 100.0) if total_expected > 0 else 0.0

    # Aggregate daily, weekly, monthly trends across available panels
    trends: Dict[str, List[Dict[str, Any]]] = {}
    for gran in ("daily", "weekly", "monthly"):
        agg: Dict[str, Dict[str, float]] = defaultdict(lambda: {"actual_wh": 0.0, "expected_wh": 0.0, "loss_wh": 0.0})
        for ps in available_panels:
            for row in ps[gran]:
                agg[row["period"]]["actual_wh"] += row["actual_wh"]
                agg[row["period"]]["expected_wh"] += row["expected_wh"]
                agg[row["period"]]["loss_wh"] += row["loss_wh"]
        trends[gran] = [
            {
                "period": k,
                "actual_wh": round(v["actual_wh"], 2),
                "expected_wh": round(v["expected_wh"], 2),
                "loss_wh": round(v["loss_wh"], 2),
                "loss_kwh": round(v["loss_wh"] / 1000.0, 4),
            }
            for k, v in sorted(agg.items())
        ]

    # Aggregate fault-associated losses across available panels
    fault_agg: Dict[str, Dict[str, Any]] = defaultdict(lambda: {"loss_wh": 0.0, "intervals": 0})
    for ps in available_panels:
        for fb in ps["fault_breakdown"]:
            fault_agg[fb["fault_class"]]["loss_wh"] += fb["loss_wh"]
            fault_agg[fb["fault_class"]]["intervals"] += fb["intervals"]

    fault_losses = []
    for f_name, f_val in fault_agg.items():
        share = (f_val["loss_wh"] / total_loss * 100.0) if total_loss > 0 else 0.0
        fault_losses.append({
            "fault_class": f_name,
            "loss_wh": round(f_val["loss_wh"], 2),
            "loss_kwh": round(f_val["loss_wh"] / 1000.0, 4),
            "share_pct": round(share, 1),
            "intervals": f_val["intervals"],
            "is_significant": f_name != "Normal" and share >= SIGNIFICANT_LOSS_PCT and f_val["loss_wh"] > 0,
        })
    fault_losses.sort(key=lambda r: r["loss_wh"], reverse=True)

    return {
        "available": True,
        "unavailable_reason": None,
        "data_sources": sorted({
            source
            for panel_summary in available_panels
            for source in panel_summary["data_sources"]
        }),
        "is_estimated": True,
        "total_actual_wh": round(total_actual, 2),
        "total_expected_wh": round(total_expected, 2),
        "total_estimated_loss_wh": round(total_loss, 2),
        "total_estimated_loss_kwh": round(total_loss / 1000.0, 4),
        "overall_loss_pct": round(overall_pct, 1),
        "significant_fault_losses": fault_losses,
        "string_summaries": string_summaries,
        "panel_summaries": panel_summaries,
        "trends": trends,
        "methodology": FORMULA_DOCUMENTATION,
    }
