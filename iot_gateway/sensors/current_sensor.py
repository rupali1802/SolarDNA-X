"""
Panel current via an ACS712 (or similar) Hall-effect sensor, read through
an ADS1115 ADC channel. Output swings around VCC/2 with current -- see
docs/HARDWARE_WIRING.md.
"""
import random
from typing import Optional

from iot_gateway.sensors.base import Sensor
from iot_gateway import config


class CurrentSensor(Sensor):
    name = "current"

    def __init__(self):
        self._adc = None
        if not config.SIMULATION_MODE:
            try:
                import board
                import busio
                import adafruit_ads1x15.ads1115 as ADS
                from adafruit_ads1x15.analog_in import AnalogIn

                i2c = busio.I2C(board.SCL, board.SDA)
                ads = ADS.ADS1115(i2c, address=config.ADS1115_I2C_ADDRESS)
                channel = getattr(ADS, f"P{config.CURRENT_ADC_CHANNEL}")
                self._adc = AnalogIn(ads, channel)
            except Exception as e:
                raise RuntimeError(
                    f"Could not initialise ADS1115 for current sensing ({e}). Check wiring, "
                    "or set SIMULATION_MODE=true in .env to develop without hardware."
                )

    def _read_raw(self) -> Optional[float]:
        if config.SIMULATION_MODE or self._adc is None:
            return round(random.uniform(6.0, 10.0), 2)
        adc_voltage = self._adc.voltage
        current = (adc_voltage - config.CURRENT_SENSOR_ZERO_OFFSET_V) / config.CURRENT_SENSOR_SENSITIVITY_V_PER_A
        return round(max(current, 0.0), 3)
