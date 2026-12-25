"""
SolarDNA-X Raspberry Pi IoT Gateway entrypoint.

    python iot_gateway/main.py

Loop each cycle: flush any buffered readings from last time -> read every
sensor -> validate/timestamp/attach panel ID -> compute basic values ->
send (MQTT or REST, per config.TRANSPORT) -> buffer locally on failure.

One bad sensor reading is logged and skipped -- it never crashes the loop
(§5.12, §63). Set SIMULATION_MODE=true in .env to run this whole loop
(including "hardware" reads) without any physical sensors attached, for
development and for the acceptance-test demo.
"""
import logging
import time
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from iot_gateway import config
from iot_gateway.data import buffer
from iot_gateway.communication import mqtt_client, api_client

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("solardna.gateway")

SENSOR_SPECS = [
    ("voltage", "iot_gateway.sensors.voltage_sensor", "VoltageSensor"),
    ("current", "iot_gateway.sensors.current_sensor", "CurrentSensor"),
    ("temperature", "iot_gateway.sensors.temperature_sensor", "TemperatureSensor"),
    ("irradiance", "iot_gateway.sensors.irradiance_sensor", "IrradianceSensor"),
]


def init_sensors() -> dict:
    """Each sensor is initialised independently -- if one fails (missing
    hardware, wiring issue), the gateway logs it and keeps running with
    the rest (§5.12, §63) instead of refusing to start at all."""
    sensors = {}
    for key, module_path, class_name in SENSOR_SPECS:
        try:
            module = __import__(module_path, fromlist=[class_name])
            sensors[key] = getattr(module, class_name)()
            logger.info("Initialised %s sensor.", key)
        except Exception as e:
            logger.error("Could not initialise %s sensor: %s -- this field will be null until fixed.", key, e)
            sensors[key] = None
    return sensors


def read_all(sensors: dict) -> dict:
    return {key: (sensor.read() if sensor is not None else None) for key, sensor in sensors.items()}


def build_payload(values: dict) -> dict:
    voltage, current = values.get("voltage"), values.get("current")
    power = round(voltage * current, 4) if voltage is not None and current is not None else None
    return {
        "panel_id": config.PANEL_ID,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "voltage": voltage,
        "current": current,
        "power": power,  # backend recomputes from V*I regardless (§4) -- sent for local logging only
        "temperature": values.get("temperature"),
        "irradiance": values.get("irradiance"),
        "source": "SIMULATION" if config.SIMULATION_MODE else "REAL_SENSOR",
    }


def _dispatch(payload: dict) -> bool:
    return mqtt_client.publish_reading(payload) if config.TRANSPORT == "mqtt" else api_client.send_reading(payload)


def send_with_retry(payload: dict, attempts: int = None) -> bool:
    attempts = attempts or config.MAX_RETRY_ATTEMPTS
    for attempt in range(1, attempts + 1):
        if _dispatch(payload):
            return True
        logger.warning("Send attempt %d/%d failed for panel %s.", attempt, attempts, payload["panel_id"])
        if attempt < attempts:
            time.sleep(min(2 ** attempt, 10))
    return False


def flush_buffer() -> None:
    pending = buffer.pending_count()
    if pending == 0:
        return
    logger.info("Attempting to flush %d buffered reading(s)...", pending)
    for record_id, payload in buffer.fetch_batch(limit=50):
        if _dispatch(payload):
            buffer.mark_sent(record_id)
        else:
            break  # still offline -- stop for this cycle, retry again next loop
    remaining = buffer.pending_count()
    if remaining < pending:
        logger.info("Flushed %d reading(s); %d still pending.", pending - remaining, remaining)


def run_one_cycle(sensors: dict) -> None:
    flush_buffer()

    values = read_all(sensors)
    payload = build_payload(values)

    if payload["voltage"] is None and payload["current"] is None and payload["temperature"] is None:
        logger.error("All sensors failed this cycle -- skipping this reading entirely.")
        return

    if send_with_retry(payload):
        logger.info("Sent reading: V=%s I=%s T=%s Irr=%s",
                     payload["voltage"], payload["current"], payload["temperature"], payload["irradiance"])
    else:
        buffer.enqueue(payload)
        logger.warning("Backend/broker unreachable after retries -- reading buffered locally.")


def main():
    if not config.PANEL_ID:
        logger.error(
            "PANEL_ID is not set. Register the panel in SolarDNA-X first (Admin > Register Panel), "
            "then set PANEL_ID in iot_gateway/.env to its Energy DNA ID (e.g. SDNA-2026-00001). Exiting."
        )
        return

    logger.info("Starting SolarDNA-X gateway for panel %s (transport=%s, simulation_mode=%s)",
                config.PANEL_ID, config.TRANSPORT, config.SIMULATION_MODE)

    sensors = init_sensors()

    while True:
        try:
            run_one_cycle(sensors)
        except Exception as e:
            # Absolute last line of defence -- the loop itself must never die (§5.12, §63)
            logger.exception("Unexpected error in gateway loop: %s", e)
        time.sleep(config.SENSOR_INTERVAL)


if __name__ == "__main__":
    main()
