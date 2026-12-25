"""
Backend-aggregated analytics for the Dashboard (§30) and Analytics page
(§38). Aggregation happens in SQL -- raw readings are never shipped
wholesale to the frontend.
"""
from typing import Optional
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.user import User
from app.models.panel import SolarPanel, PanelStatus
from app.models.energy_dna import EnergyDNA
from app.models.telemetry import ProcessedReading
from app.models.alert import Alert
from app.models.maintenance import MaintenanceRecord, MaintenanceStatus
from app.models.sms import SMSNotificationLog
from app.api.deps import require_operator_or_admin
from app.services.sms_service import (
    active_provider_info,
    get_or_create_sms_settings,
    get_registered_account_recipients,
    get_sms_counts,
    resolve_recipients,
)
from app.services.alert_service import format_alert_message

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/dashboard-summary")
def dashboard_summary(db: Session = Depends(get_db), _user: User = Depends(require_operator_or_admin)):
    total_panels = db.query(func.count(SolarPanel.id)).scalar() or 0

    category_counts = dict(
        db.query(EnergyDNA.health_category, func.count(EnergyDNA.id)).group_by(EnergyDNA.health_category).all()
    )
    avg_health = db.query(func.avg(EnergyDNA.health_score)).scalar()
    total_power = db.query(func.sum(EnergyDNA.last_power)).scalar()

    recent_alerts = db.query(Alert).order_by(Alert.created_at.desc()).limit(10).all()
    maintenance_due = (
        db.query(func.count(MaintenanceRecord.id))
        .filter(MaintenanceRecord.status.in_([MaintenanceStatus.OPEN, MaintenanceStatus.IN_PROGRESS]))
        .scalar() or 0
    )

    sms_cfg = get_or_create_sms_settings(db)
    sms_counts = get_sms_counts(db)
    recent_sms = (
        db.query(SMSNotificationLog)
        .order_by(SMSNotificationLog.created_at.desc(), SMSNotificationLog.id.desc())
        .limit(8)
        .all()
    )
    recent_sms_panel_ids = {log.panel_id for log in recent_sms if log.panel_id is not None}
    current_panel_names = (
        dict(db.query(SolarPanel.id, SolarPanel.name).filter(SolarPanel.id.in_(recent_sms_panel_ids)).all())
        if recent_sms_panel_ids else {}
    )
    provider, gateway_configured = active_provider_info()
    db.commit()

    return {
        "total_panels": total_panels,
        "healthy": (category_counts.get("Excellent", 0) or 0) + (category_counts.get("Good", 0) or 0),
        "warning": category_counts.get("Warning", 0) or 0,
        "critical": category_counts.get("Critical", 0) or 0,
        "average_health": round(avg_health, 1) if avg_health is not None else None,
        "current_total_power_w": round(total_power, 1) if total_power is not None else 0,
        "maintenance_due": maintenance_due,
        "recent_alerts": [
            {"id": a.id, "panel_id": a.panel_id, "level": a.level.value, "message": format_alert_message(a),
             "created_at": a.created_at.isoformat()}
            for a in recent_alerts
        ],
        "sms_summary": {
            "is_enabled": sms_cfg.is_enabled,
            "mobile_number": sms_cfg.mobile_number or "",
            "registered_accounts": get_registered_account_recipients(db),
            "effective_recipients": resolve_recipients(db, sms_cfg),
            "notify_on_warning": sms_cfg.notify_on_warning,
            "notify_on_critical": sms_cfg.notify_on_critical,
            "warning_cooldown_minutes": sms_cfg.warning_cooldown_minutes,
            "critical_cooldown_minutes": sms_cfg.critical_cooldown_minutes,
            "active_provider": provider,
            "gateway_configured": gateway_configured,
            "counts": sms_counts,
            "recent_sms": [
                {
                    "id": s.id,
                    "panel_id": s.panel_id,
                    "energy_dna_id": s.energy_dna_id,
                    "panel_name": current_panel_names.get(s.panel_id, s.panel_name),
                    "alert_type": s.alert_type,
                    "severity": s.severity,
                    "recipient_number": s.recipient_number,
                    "message_body": s.message_body,
                    "display_message_body": (
                        s.message_body.replace(s.panel_name, current_panel_names[s.panel_id])
                        if s.panel_name and s.panel_id in current_panel_names
                        else s.message_body
                    ),
                    "status": s.status.value if hasattr(s.status, "value") else str(s.status),
                    "provider": s.provider,
                    "created_at": s.created_at.isoformat(),
                }
                for s in recent_sms
            ],
        },
    }


@router.get("/power-trend")
def power_trend(panel_id: Optional[int] = None, hours: int = Query(default=24, le=24 * 30),
                 db: Session = Depends(get_db), _user: User = Depends(require_operator_or_admin)):
    since = datetime.now(timezone.utc) - timedelta(hours=hours)
    query = db.query(ProcessedReading.timestamp, ProcessedReading.power).filter(ProcessedReading.timestamp >= since)
    if panel_id:
        query = query.filter(ProcessedReading.panel_id == panel_id)
    rows = query.order_by(ProcessedReading.timestamp.asc()).limit(2000).all()
    return [{"timestamp": ts.isoformat(), "power": p} for ts, p in rows]


@router.get("/health-trend")
def health_trend(panel_id: Optional[int] = None, days: int = Query(default=30, le=365),
                  db: Session = Depends(get_db), _user: User = Depends(require_operator_or_admin)):
    from app.models.prediction import HealthPrediction
    since = datetime.now(timezone.utc) - timedelta(days=days)
    query = db.query(HealthPrediction.created_at, HealthPrediction.health_score).filter(
        HealthPrediction.created_at >= since
    )
    if panel_id:
        query = query.filter(HealthPrediction.panel_id == panel_id)
    rows = query.order_by(HealthPrediction.created_at.asc()).limit(2000).all()
    return [{"timestamp": ts.isoformat(), "health_score": s} for ts, s in rows]


@router.get("/health-distribution")
def health_distribution(db: Session = Depends(get_db), _user: User = Depends(require_operator_or_admin)):
    rows = db.query(EnergyDNA.health_category, func.count(EnergyDNA.id)).group_by(EnergyDNA.health_category).all()
    return [{"category": c or "Unknown", "count": n} for c, n in rows]


@router.get("/fault-distribution")
def fault_distribution(db: Session = Depends(get_db), _user: User = Depends(require_operator_or_admin)):
    rows = db.query(EnergyDNA.fault_class, func.count(EnergyDNA.id)).group_by(EnergyDNA.fault_class).all()
    return [{"fault_class": c or "Unknown", "count": n} for c, n in rows]


@router.get("/maintenance-status")
def maintenance_status_breakdown(db: Session = Depends(get_db), _user: User = Depends(require_operator_or_admin)):
    rows = db.query(MaintenanceRecord.status, func.count(MaintenanceRecord.id)).group_by(MaintenanceRecord.status).all()
    return [{"status": s.value, "count": n} for s, n in rows]


@router.get("/panel-comparison")
def panel_comparison(
    hours: int = Query(default=24 * 30, ge=1, le=24 * 365),
    db: Session = Depends(get_db),
    _user: User = Depends(require_operator_or_admin),
):
    """Compare registered panels/strings side-by-side and highlight underperformers."""
    since = datetime.now(timezone.utc) - timedelta(hours=hours)
    panels = (
        db.query(SolarPanel)
        .filter(SolarPanel.status != PanelStatus.DECOMMISSIONED)
        .order_by(SolarPanel.id.asc())
        .all()
    )

    agg_rows = (
        db.query(
            ProcessedReading.panel_id,
            func.count(ProcessedReading.id).label("cnt"),
            func.avg(ProcessedReading.power).label("avg_power"),
            func.avg(ProcessedReading.efficiency).label("avg_eff"),
            func.avg(ProcessedReading.temp_deviation).label("avg_temp_dev"),
        )
        .filter(ProcessedReading.timestamp >= since)
        .group_by(ProcessedReading.panel_id)
        .all()
    )
    agg_map = {r.panel_id: r for r in agg_rows}

    entries = []
    for p in panels:
        dna = p.energy_dna
        agg = agg_map.get(p.id)
        cnt = int(agg.cnt) if agg else 0
        avg_power = float(agg.avg_power) if (agg and agg.avg_power is not None) else (
            float(dna.last_power) if dna and dna.last_power is not None else None
        )
        avg_eff = float(agg.avg_eff) if (agg and agg.avg_eff is not None) else (
            float(dna.last_efficiency) if dna and dna.last_efficiency is not None else None
        )
        avg_temp_dev = float(agg.avg_temp_dev) if (agg and agg.avg_temp_dev is not None) else None
        health_score = float(dna.health_score) if dna and dna.health_score is not None else None
        health_cat = dna.health_category if dna else None
        fault_class = dna.fault_class if dna else None
        fault_count = int(dna.fault_count or 0) if dna else 0

        entries.append({
            "panel_id": p.id,
            "energy_dna_id": p.energy_dna_id,
            "name": p.name.strip(),
            "location": p.location,
            "rated_power": float(p.rated_power),
            "status": p.status.value,
            "reading_count": cnt,
            "last_reading_at": dna.last_reading_at.isoformat() if dna and dna.last_reading_at else None,
            "data_source": dna.last_data_source if dna else None,
            "avg_power_w": round(avg_power, 2) if avg_power is not None else None,
            "latest_power_w": round(float(dna.last_power), 2) if dna and dna.last_power is not None else None,
            "avg_efficiency_pct": round(avg_eff * 100.0, 1) if avg_eff is not None else None,
            "avg_temp_deviation_c": round(avg_temp_dev, 2) if avg_temp_dev is not None else None,
            "health_score": round(health_score, 1) if health_score is not None else None,
            "health_category": health_cat,
            "fault_class": fault_class,
            "fault_count": fault_count,
        })

    # Rank panels with observed telemetry/health by efficiency (tie-breaker: health_score, avg_power_w)
    scored = [
        e for e in entries
        if e["avg_efficiency_pct"] is not None or e["health_score"] is not None
    ]
    scored.sort(
        key=lambda e: (
            e["avg_efficiency_pct"] if e["avg_efficiency_pct"] is not None else -1.0,
            e["health_score"] if e["health_score"] is not None else -1.0,
            e["avg_power_w"] if e["avg_power_w"] is not None else -1.0,
        ),
        reverse=True,
    )

    best = scored[0] if scored else None
    best_eff = best["avg_efficiency_pct"] if best else None

    underperforming = []
    for e in entries:
        reasons = []
        gap_pct = None
        if best and best["panel_id"] != e["panel_id"] and best_eff and best_eff > 0 and e["avg_efficiency_pct"] is not None:
            gap_pct = round((best_eff - e["avg_efficiency_pct"]) / best_eff * 100.0, 1)
            if gap_pct >= 15.0:
                reasons.append(f"{gap_pct:.1f}% lower efficiency than {best['name']}")
        elif best and best["panel_id"] == e["panel_id"]:
            gap_pct = 0.0

        if e["health_category"] in ("Warning", "Critical"):
            reasons.append(f"Health status {e['health_category']} ({e['health_score']})")
        if e["fault_class"] and e["fault_class"] != "Normal":
            reasons.append(f"Fault: {e['fault_class']}")

        has_data = e["avg_efficiency_pct"] is not None or e["health_score"] is not None
        if not has_data:
            e["performance_status"] = "NO_DATA"
            e["is_underperforming"] = False
        elif reasons:
            e["performance_status"] = "POOR"
            e["is_underperforming"] = True
            underperforming.append(e)
        else:
            e["performance_status"] = "GOOD"
            e["is_underperforming"] = False

        e["efficiency_gap_pct"] = gap_pct
        e["reasons"] = reasons

    # Sort output: best performers first or poor performers clearly visible; keep scored order + NO_DATA at end
    no_data = [e for e in entries if e["performance_status"] == "NO_DATA"]
    ordered = scored + no_data
    poor_performer = underperforming[-1] if underperforming else (scored[-1] if len(scored) >= 2 else None)

    if len(scored) < 2:
        summary_note = (
            "Register at least two panels or strings (for example PV-STRING-S1 and PV-STRING-S2) "
            "with telemetry readings to enable peer performance comparison."
        )
    elif underperforming:
        names = ", ".join(f"{u['name']} ({u['energy_dna_id']})" for u in underperforming)
        summary_note = f"Underperforming panel/string detected: {names} compared against best performer {best['name']}."
    else:
        summary_note = f"All {len(scored)} monitored panels/strings are operating within normal peer performance bounds."

    return {
        "window_hours": hours,
        "panel_count": len(entries),
        "compared_count": len(scored),
        "best_performer": best,
        "poor_performer": poor_performer,
        "underperforming_panels": underperforming,
        "panels": ordered,
        "summary_note": summary_note,
    }


@router.get("/energy-loss")
def energy_loss_estimation(
    panel_id: Optional[int] = None,
    db: Session = Depends(get_db),
    _user: User = Depends(require_operator_or_admin),
):
    """Estimate PV energy generation loss (Wh / kWh) vs. STC+temperature expected output."""
    from app.services.energy_loss_service import compute_energy_loss_report
    return compute_energy_loss_report(db, panel_id=panel_id)
