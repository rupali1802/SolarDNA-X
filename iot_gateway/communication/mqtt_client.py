"""
Publishes telemetry to solardna/panels/{PANEL_ID}/telemetry (§7).
Preferred transport (§10) -- lighter weight for many small periodic
messages than REST. main.py falls back to api_client.py, and to
data/buffer.py, if this fails.
"""
import json
import logging

from iot_gateway import config

logger = logging.getLogger("solardna.mqtt")

_client = None


def _get_client():
    global _client
    if _client is not None:
        return _client
    import paho.mqtt.client as mqtt

    _client = mqtt.Client(callback_api_version=mqtt.CallbackAPIVersion.VERSION2)
    if config.MQTT_USERNAME:
        _client.username_pw_set(config.MQTT_USERNAME, config.MQTT_PASSWORD)
    _client.connect(config.MQTT_BROKER, config.MQTT_PORT, keepalive=30)
    _client.loop_start()
    return _client


def publish_reading(reading: dict) -> bool:
    """True on a confirmed publish, False otherwise -- never raises (§5.11)."""
    try:
        client = _get_client()
        topic = f"{config.MQTT_TOPIC_PREFIX}/{config.PANEL_ID}/telemetry"
        info = client.publish(topic, json.dumps(reading), qos=1)
        info.wait_for_publish(timeout=5)
        return info.is_published()
    except Exception as e:
        logger.warning("MQTT publish failed: %s", e)
        return False
