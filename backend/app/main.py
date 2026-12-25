"""
SolarDNA-X backend entrypoint.

    uvicorn app.main:app --reload --port 8000

Wires every router under settings.API_V1_PREFIX (/api/v1/*), the
WebSocket endpoint, CORS, and the startup hooks that load the trained
ML models + (optionally) connect the MQTT subscriber.
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.api import (
    auth, users, panels, telemetry, energy_dna,
    predictions, maintenance, analytics, alerts, reports, websocket,
)

app = FastAPI(
    title=settings.PROJECT_NAME,
    version="1.0.0",
    description=(
        "Energy DNA framework for intelligent solar panel lifecycle management "
        "using IoT and a cognitive digital twin."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router, prefix=settings.API_V1_PREFIX)
app.include_router(users.router, prefix=settings.API_V1_PREFIX)
app.include_router(panels.router, prefix=settings.API_V1_PREFIX)
app.include_router(telemetry.router, prefix=settings.API_V1_PREFIX)
app.include_router(energy_dna.router, prefix=settings.API_V1_PREFIX)
app.include_router(predictions.router, prefix=settings.API_V1_PREFIX)
app.include_router(maintenance.router, prefix=settings.API_V1_PREFIX)
app.include_router(analytics.router, prefix=settings.API_V1_PREFIX)
app.include_router(alerts.router, prefix=settings.API_V1_PREFIX)
app.include_router(reports.router, prefix=settings.API_V1_PREFIX)
app.include_router(websocket.router)  # /ws/panels/{id} -- native WebSocket, no /api/v1 prefix


@app.on_event("startup")
def on_startup():
    from sqlalchemy import inspect, text
    from app.core.database import Base, engine
    import app.models  # noqa: F401 -- ensure all tables including SMS tables exist
    Base.metadata.create_all(bind=engine)

    # Idempotent column migration for existing databases (users.phone_number)
    inspector = inspect(engine)
    if "users" in inspector.get_table_names():
        cols = {c["name"] for c in inspector.get_columns("users")}
        if "phone_number" not in cols:
            with engine.begin() as conn:
                conn.execute(text("ALTER TABLE users ADD COLUMN phone_number VARCHAR(32)"))

    from app.ml.model_loader import get_registry
    registry = get_registry()
    for name, lm in [("health", registry.health), ("fault", registry.fault), ("rul", registry.rul)]:
        status = "available" if lm.available else "NOT TRAINED YET -- run scripts/train_*.py"
        print(f"[startup] {name} model: {status} (version={lm.version})")

    if settings.MQTT_ENABLED:
        try:
            from app.mqtt.client import start_mqtt_client
            start_mqtt_client()
        except Exception as e:
            print(f"[startup] MQTT client did not start (this is fine for REST-only demos): {e}")


@app.get("/")
def root():
    return {"service": settings.PROJECT_NAME, "status": "ok", "docs": "/docs"}


@app.get("/health")
def health_check():
    return {"status": "ok"}
