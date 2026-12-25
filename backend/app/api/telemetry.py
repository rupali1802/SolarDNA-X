"""
POST /api/v1/telemetry (§8) -- the REST ingestion path. Mirrors the MQTT
path in app/mqtt/client.py; BOTH call the exact same telemetry_service,
so switching transports never changes downstream behaviour (architecture
requirement in §10).
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.user import User
from app.schemas.telemetry import TelemetryIn, TelemetryIngestResult
from app.services import telemetry_service
from app.api.deps import require_operator_or_admin
from app.api.websocket import broadcast_panel_update

router = APIRouter(prefix="/telemetry", tags=["telemetry"])


@router.post("", response_model=TelemetryIngestResult)
async def ingest_telemetry(payload: TelemetryIn, db: Session = Depends(get_db)):
    """No auth required here on purpose -- this is the endpoint the Raspberry
    Pi gateway calls directly (§8). Panel identity is verified via panel_id
    (Energy DNA ID) existing in the database, not a user session."""
    try:
        result = telemetry_service.ingest_reading(db, payload)
    except telemetry_service.UnknownPanelError as e:
        raise HTTPException(status_code=404, detail=str(e))

    await broadcast_panel_update(payload.panel_id, db)
    return result


@router.get("/{energy_dna_id}/recent")
def recent_readings(energy_dna_id: str, limit: int = 100, db: Session = Depends(get_db),
                     _user: User = Depends(require_operator_or_admin)):
    from app.services import panel_service
    from app.models.telemetry import SensorReading

    panel = panel_service.get_panel_by_dna_id(db, energy_dna_id)
    if not panel:
        raise HTTPException(status_code=404, detail="Panel not found")

    rows = (
        db.query(SensorReading)
        .filter(SensorReading.panel_id == panel.id)
        .order_by(SensorReading.timestamp.desc())
        .limit(min(limit, 1000))
        .all()
    )
    return [
        {
            "timestamp": r.timestamp.isoformat(), "voltage": r.voltage, "current": r.current,
            "power": r.power, "temperature": r.temperature, "irradiance": r.irradiance,
            "source": r.source.value,
        }
        for r in rows
    ]
