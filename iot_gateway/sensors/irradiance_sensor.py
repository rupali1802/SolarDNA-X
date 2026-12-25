"""
Irradiance via a BH1750 ambient light sensor (I2C), converted from lux to
an approximate W/m^2 figure. A calibrated pyranometer is more accurate
for research-grade measurement -- see docs/HARDWARE_WIRING.md for the
tradeoffs and an alternative LDR + voltage-divider circuit.
"""
import random
from typing import Optional

from iot_gateway.sensors.base import Sensor
from iot_gateway import config


class IrradianceSensor(Sensor):
    name = "irradiance"

    def __init__(self):
        self._bus = None
        if not config.SIMULATION_MODE and config.IRRADIANCE_SENSOR_TYPE == "bh1750":
            try:
                import smbus2
                self._bus = smbus2.SMBus(1)
                self._bus.write_byte(config.BH1750_I2C_ADDRESS, 0x10)  # continuous high-res mode
            except Exception as e:
                raise RuntimeError(
                    f"Could not initialise BH1750 over I2C ({e}). Check wiring/address "
                    "(docs/HARDWARE_WIRING.md), or set SIMULATION_MODE=true in .env."
                )

    def _read_raw(self) -> Optional[float]:
        if config.SIMULATION_MODE or self._bus is None:
            return round(random.uniform(200.0, 1000.0), 1)

        data = self._bus.read_i2c_block_data(config.BH1750_I2C_ADDRESS, 0x10, 2)
        lux = (data[0] << 8 | data[1]) / 1.2
        return round(lux * config.LUX_TO_WM2_FACTOR, 1)
