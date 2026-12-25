"""
Report generation (§41) -- real PDF (reportlab) and CSV export, built
only from actual database data.
"""
import csv
import io
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.user import User
from app.models.telemetry import ProcessedReading
from app.api.deps import require_operator_or_admin
from app.services import panel_service

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("/panel/{energy_dna_id}/health.pdf")
def panel_health_report_pdf(energy_dna_id: str, db: Session = Depends(get_db),
                             _user: User = Depends(require_operator_or_admin)):
    panel = panel_service.get_panel_by_dna_id(db, energy_dna_id)
    if not panel:
        raise HTTPException(status_code=404, detail="Panel not found")

    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas

    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    width, height = A4

    c.setFont("Helvetica-Bold", 16)
    c.drawString(20 * mm, height - 20 * mm, "SolarDNA-X -- Panel Health Report")
    c.setFont("Helvetica", 9)
    c.drawString(20 * mm, height - 27 * mm, f"Generated {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}")
    c.line(20 * mm, height - 30 * mm, width - 20 * mm, height - 30 * mm)

    dna = panel.energy_dna
    rul_note = ""
    if dna and dna.rul_is_prototype:
        rul_note = "  [Prototype estimate -- see methodology in AI Insights]"

    lines = [
        ("Identity", ""),
        (f"Energy DNA ID: {panel.energy_dna_id}", ""),
        (f"Name: {panel.name}", ""),
        (f"Serial number: {panel.serial_number}", ""),
        (f"Manufacturer / Model: {panel.manufacturer or '-'} / {panel.model or '-'}", ""),
        (f"Rated power: {panel.rated_power} W", ""),
        (f"Status: {panel.status.value}", ""),
        ("", ""),
        ("Current condition", ""),
        (f"Calculated Health Index: {dna.health_score if dna and dna.health_score is not None else 'N/A'} "
         f"({dna.health_category if dna else 'N/A'}) [Formula-based]", ""),
        (f"Fault class: {dna.fault_class if dna else 'N/A'} "
         f"(confidence {round((dna.fault_probability or 0) * 100, 1) if dna else 'N/A'}%)", ""),
        (f"RUL estimate: {f'{dna.rul_years} years{rul_note}' if dna and dna.rul_years is not None else 'Not available - insufficient lifetime data'}", ""),
        (f"Last reading: {dna.last_reading_at if dna else 'N/A'}  (source: {dna.last_data_source if dna else 'N/A'})", ""),
        (f"Maintenance events: {dna.maintenance_count if dna else 0}   Fault events: {dna.fault_count if dna else 0}", ""),
    ]
    y = height - 40 * mm
    for text, _ in lines:
        if text in ("Identity", "Current condition"):
            c.setFont("Helvetica-Bold", 12)
        else:
            c.setFont("Helvetica", 10)
        c.drawString(20 * mm, y, text)
        y -= 7 * mm

    c.setFont("Helvetica-Oblique", 7)
    c.drawString(20 * mm, 15 * mm,
                 "Generated from live SolarDNA-X database records. Source labels (REAL_SENSOR / "
                 "SIMULATION / DATASET) are preserved throughout -- see the Live Monitoring tab.")

    c.showPage()
    c.save()
    buf.seek(0)
    return Response(
        content=buf.getvalue(), media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={energy_dna_id}-health-report.pdf"},
    )


@router.get("/panel/{energy_dna_id}/readings.csv")
def panel_readings_csv(energy_dna_id: str, db: Session = Depends(get_db),
                        _user: User = Depends(require_operator_or_admin)):
    panel = panel_service.get_panel_by_dna_id(db, energy_dna_id)
    if not panel:
        raise HTTPException(status_code=404, detail="Panel not found")

    rows = (
        db.query(ProcessedReading)
        .filter(ProcessedReading.panel_id == panel.id)
        .order_by(ProcessedReading.timestamp.desc()).limit(5000).all()
    )
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["timestamp", "voltage", "current", "power", "temperature",
                      "irradiance", "efficiency", "is_outlier"])
    for r in rows:
        writer.writerow([r.timestamp.isoformat(), r.voltage, r.current, r.power,
                          r.temperature, r.irradiance, r.efficiency, r.is_outlier])

    return Response(
        content=buf.getvalue(), media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={energy_dna_id}-readings.csv"},
    )
