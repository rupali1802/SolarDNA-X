"""
Backend MQTT subscriber (§7, §10). Subscribes to
    solardna/panels/+/telemetry
and feeds every message into the EXACT SAME telemetry_service.ingest_reading()
pipeline the REST endpoint uses -- one pipeline, two transports. Switching a
Raspberry Pi from REST to MQTT (or back) never changes backend behaviour.

Requires a running broker (docker-compose provides mosquitto). If the
broker isn't reachable, main.py's startup hook logs it and the REST
endpoint keeps working normally -- MQTT is additive, not required.
"""
import json
import threading

from app.core.config import settings

_client = None


def _on_connect(client, userdata, flags, reason_code, properties=None):
    topic = f"{settings.MQTT_TOPIC_PREFIX}/+/telemetry"
    client.subscribe(topic)
    print(f"[mqtt] connected (reason_code={reason_code}), subscribed to {topic}")


def _on_disconnect(client, userdata, flags, reason_code, properties=None):
    print(f"[mqtt] disconnected (reason_code={reason_code}) -- paho will auto-reconnect")


def _on_message(client, userdata, msg):
    from app.core.database import SessionLocal
    from app.schemas.telemetry import TelemetryIn
    from app.services import telemetry_service

    try:
        payload_dict = json.loads(msg.payload.decode("utf-8"))
        payload = TelemetryIn(**payload_dict)
    except Exception as e:
        print(f"[mqtt] dropped malformed message on {msg.topic}: {e}")
        return

    db = SessionLocal()
    try:
        result = telemetry_service.ingest_reading(db, payload)
        print(f"[mqtt] ingested reading id={result.reading_id} for panel={payload.panel_id}")
    except telemetry_service.UnknownPanelError as e:
        print(f"[mqtt] {e}")
    except Exception as e:
        print(f"[mqtt] ingestion error: {e}")
    finally:
        db.close()


def start_mqtt_client():
    """Connects asynchronously on a background thread so a slow/unreachable
    broker never blocks API startup (§63 -- backend must stay usable even
    if MQTT is unavailable)."""
    global _client
    import paho.mqtt.client as mqtt

    _client = mqtt.Client(callback_api_version=mqtt.CallbackAPIVersion.VERSION2)
    if settings.MQTT_USERNAME:
        _client.username_pw_set(settings.MQTT_USERNAME, settings.MQTT_PASSWORD)
    _client.on_connect = _on_connect
    _client.on_disconnect = _on_disconnect
    _client.on_message = _on_message
    _client.reconnect_delay_set(min_delay=1, max_delay=30)

    _client.connect_async(settings.MQTT_BROKER, settings.MQTT_PORT, keepalive=60)
    thread = threading.Thread(target=_client.loop_forever, daemon=True, name="mqtt-loop")
    thread.start()
    print(f"[mqtt] connecting to {settings.MQTT_BROKER}:{settings.MQTT_PORT} ...")
