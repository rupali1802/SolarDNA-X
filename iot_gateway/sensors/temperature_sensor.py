"""
Panel temperature via a DS18B20 1-Wire digital sensor (waterproof probe
versions are common for backsheet mounting). Requires the kernel 1-Wire
overlay in /boot/config.txt:
    dtoverlay=w1-gpio
See docs/HARDWARE_WIRING.md for wiring (needs a 4.7k pull-up resistor).
"""
import glob
import random
from typing import Optional

from iot_gateway.sensors.base import Sensor
from iot_gateway import config


class TemperatureSensor(Sensor):
    name = "temperature"

    def __init__(self):
        self._device_path = None
        if not config.SIMULATION_MODE and config.TEMPERATURE_SENSOR_TYPE == "ds18b20":
            self._device_path = self._find_device()
            if self._device_path is None:
                raise RuntimeError(
                    "No DS18B20 found on the 1-Wire bus. Confirm `dtoverlay=w1-gpio` is enabled "
                    "and the pull-up resistor is wired (docs/HARDWARE_WIRING.md), or set "
                    "SIMULATION_MODE=true in .env to develop without hardware."
                )

    def _find_device(self) -> Optional[str]:
        if config.DS18B20_DEVICE_ID:
            path = f"/sys/bus/w1/devices/{config.DS18B20_DEVICE_ID}/w1_slave"
            return path if glob.glob(path) else None
        matches = glob.glob("/sys/bus/w1/devices/28-*/w1_slave")
        return matches[0] if matches else None

    def _read_raw(self) -> Optional[float]:
        if config.SIMULATION_MODE or self._device_path is None:
            return round(random.uniform(30.0, 55.0), 1)

        with open(self._device_path, "r") as f:
            lines = f.readlines()
        if len(lines) < 2 or "YES" not in lines[0]:
            return None  # CRC check failed -- treat as a dropped reading, not a crash (§5.12)
        temp_str = lines[1].split("t=")[-1].strip()
        return round(int(temp_str) / 1000.0, 2)
