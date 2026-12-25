"""
REST transport: POST {BACKEND_URL}/api/v1/telemetry (§8, §10). Same
payload shape as the MQTT path -- the backend's telemetry_service treats
both identically, so TRANSPORT can be switched in .env without touching
this gateway's logic.
"""
import logging

from iot_gateway import config

logger = logging.getLogger("solardna.api_client")


def send_reading(reading: dict) -> bool:
    """True on HTTP 2xx, False otherwise -- never raises (§5.11), including
    if the `requests` package itself isn't installed yet."""
    try:
        import requests
    except ImportError:
        logger.error("The 'requests' package is not installed -- run: pip install -r requirements.txt")
        return False

    url = f"{config.BACKEND_URL.rstrip('/')}/api/v1/telemetry"
    try:
        resp = requests.post(url, json=reading, timeout=8)
        if 200 <= resp.status_code < 300:
            return True
        logger.warning("Backend rejected reading (HTTP %s): %s", resp.status_code, resp.text[:200])
        return False
    except requests.RequestException as e:
        logger.warning("REST send failed: %s", e)
        return False
