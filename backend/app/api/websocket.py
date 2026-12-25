"""
WebSocket endpoint for live dashboard updates (§25, §35, §48).
    ws://.../ws/panels/{energy_dna_id}
No page refresh needed -- the connection manager below is used by
app/api/telemetry.py and app/mqtt/client.py after every successful ingest.
"""
from typing import Dict, List
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session

router = APIRouter()


class ConnectionManager:
    def __init__(self):
        self.active: Dict[str, List[WebSocket]] = {}

    async def connect(self, panel_id: str, ws: WebSocket):
        await ws.accept()
        self.active.setdefault(panel_id, []).append(ws)

    def disconnect(self, panel_id: str, ws: WebSocket):
        if panel_id in self.active and ws in self.active[panel_id]:
            self.active[panel_id].remove(ws)
            if not self.active[panel_id]:
                del self.active[panel_id]

    async def broadcast(self, panel_id: str, message: dict):
        for ws in list(self.active.get(panel_id, [])):
            try:
                await ws.send_json(message)
            except Exception:
                self.disconnect(panel_id, ws)


manager = ConnectionManager()


@router.websocket("/ws/panels/{energy_dna_id}")
async def panel_ws(websocket: WebSocket, energy_dna_id: str):
    await manager.connect(energy_dna_id, websocket)
    try:
        while True:
            await websocket.receive_text()  # client need not send anything; this just keeps the socket open
    except WebSocketDisconnect:
        manager.disconnect(energy_dna_id, websocket)


async def broadcast_panel_update(energy_dna_id: str, db: Session):
    from app.services import panel_service
    panel = panel_service.get_panel_by_dna_id(db, energy_dna_id)
    if not panel or not panel.energy_dna:
        return
    dna = panel.energy_dna
    await manager.broadcast(energy_dna_id, {
        "type": "panel_update",
        "panel_id": energy_dna_id,
        "voltage": dna.last_voltage, "current": dna.last_current, "power": dna.last_power,
        "temperature": dna.last_temperature, "irradiance": dna.last_irradiance,
        "efficiency": dna.last_efficiency, "data_source": dna.last_data_source,
        "last_reading_at": dna.last_reading_at.isoformat() if dna.last_reading_at else None,
        "health_score": dna.health_score, "health_category": dna.health_category,
        "fault_class": dna.fault_class, "fault_probability": dna.fault_probability,
        "rul_years": dna.rul_years, "rul_is_prototype": dna.rul_is_prototype,
    })
