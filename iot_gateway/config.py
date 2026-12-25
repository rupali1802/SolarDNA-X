"""
Raspberry Pi gateway configuration. Reads from a local .env file next to
this script (copy .env.example -> .env) -- credentials are NEVER
hardcoded (§6).
"""
import os
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent / ".env")
except ImportError:
    pass  # python-dotenv not installed yet -- falls back to real environment variables only


def _bool(name: str, default: bool) -> bool:
    return os.getenv(name, str(default)).strip().lower() in ("1", "true", "yes", "on")


# --- identity & transport (§6, §54) ---
PANEL_ID = os.getenv("PANEL_ID", "")  # Energy DNA ID this Pi reports under, e.g. SDNA-2026-00001
BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")
TRANSPORT = os.getenv("TRANSPORT", "mqtt").lower()  # "mqtt" or "rest" -- switch without touching main.py

MQTT_BROKER = os.getenv("MQTT_BROKER", "localhost")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
MQTT_USERNAME = os.getenv("MQTT_USERNAME") or None
MQTT_PASSWORD = os.getenv("MQTT_PASSWORD") or None
MQTT_TOPIC_PREFIX = os.getenv("MQTT_TOPIC_PREFIX", "solardna/panels")

SENSOR_INTERVAL = float(os.getenv("SENSOR_INTERVAL", "10"))  # seconds between readings
MAX_RETRY_ATTEMPTS = int(os.getenv("MAX_RETRY_ATTEMPTS", "3"))

# True = generate physically-plausible readings instead of touching real
# hardware. Lets you develop/test the whole pipeline before wiring anything up.
SIMULATION_MODE = _bool("SIMULATION_MODE", True)

# --- ADC / sensor wiring (§3) -- see docs/HARDWARE_WIRING.md for the full diagram ---
ADS1115_I2C_ADDRESS = int(os.getenv("ADS1115_I2C_ADDRESS", "0x48"), 16)
VOLTAGE_ADC_CHANNEL = int(os.getenv("VOLTAGE_ADC_CHANNEL", "0"))
CURRENT_ADC_CHANNEL = int(os.getenv("CURRENT_ADC_CHANNEL", "1"))

# Voltage divider ratio: V_panel = V_adc * (R1+R2)/R2. Default assumes a
# divider sized for a 0-50V panel feeding the ADS1115's 0-3.3V input via a
# 100k / 6.8k pair ((100+6.8)/6.8 ~= 15.7). RECOMPUTE THIS for your panel's
# actual max Voc -- see docs/HARDWARE_WIRING.md. Getting this wrong and
# wiring panel voltage straight into the Pi WILL destroy the GPIO/ADC.
VOLTAGE_DIVIDER_RATIO = float(os.getenv("VOLTAGE_DIVIDER_RATIO", "15.7"))

# ACS712 Hall-effect current sensor: V_out = VCC/2 + sensitivity * current.
# Defaults match the common ACS712-20A module; change for -5A/-30A variants.
CURRENT_SENSOR_VCC = float(os.getenv("CURRENT_SENSOR_VCC", "5.0"))
CURRENT_SENSOR_SENSITIVITY_V_PER_A = float(os.getenv("CURRENT_SENSOR_SENSITIVITY_V_PER_A", "0.100"))
CURRENT_SENSOR_ZERO_OFFSET_V = float(os.getenv("CURRENT_SENSOR_ZERO_OFFSET_V", str(CURRENT_SENSOR_VCC / 2)))

TEMPERATURE_SENSOR_TYPE = os.getenv("TEMPERATURE_SENSOR_TYPE", "ds18b20")  # ds18b20 | analog_ntc
DS18B20_DEVICE_ID = os.getenv("DS18B20_DEVICE_ID", "")  # blank = auto-detect first sensor on the 1-Wire bus

IRRADIANCE_SENSOR_TYPE = os.getenv("IRRADIANCE_SENSOR_TYPE", "bh1750")  # bh1750 | ldr_analog
BH1750_I2C_ADDRESS = int(os.getenv("BH1750_I2C_ADDRESS", "0x23"), 16)
# Approximate lux -> W/m^2 conversion for daylight spectrum. A calibrated
# pyranometer is far more accurate for research-grade measurement -- see
# docs/HARDWARE_WIRING.md for the tradeoffs and an alternative LDR circuit.
LUX_TO_WM2_FACTOR = float(os.getenv("LUX_TO_WM2_FACTOR", "0.0079"))

BUFFER_DB_PATH = str(Path(__file__).resolve().parent / "data" / "buffer.sqlite3")
