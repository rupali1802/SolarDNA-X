"""
Panel voltage via a resistive divider into an ADS1115 ADC channel.

SAFETY: never wire panel voltage directly into Pi GPIO. A divider sized
for your panel's maximum Voc (with headroom) is mandatory -- see
docs/HARDWARE_WIRING.md for the resistor math and wiring diagram.
"""
import random
from typing import Optional

from iot_gateway.sensors.base import Sensor
from iot_gateway import config


class VoltageSensor(Sensor):
    name = "voltage"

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
                channel = getattr(ADS, f"P{config.VOLTAGE_ADC_CHANNEL}")
                self._adc = AnalogIn(ads, channel)
            except Exception as e:
                raise RuntimeError(
                    f"Could not initialise ADS1115 for voltage sensing ({e}). Check the I2C "
                    "wiring against docs/HARDWARE_WIRING.md, or set SIMULATION_MODE=true in "
                    ".env to develop without hardware."
                )

    def _read_raw(self) -> Optional[float]:
        if config.SIMULATION_MODE or self._adc is None:
            return round(random.uniform(28.0, 36.0), 2)
        adc_voltage = self._adc.voltage
        panel_voltage = adc_voltage * config.VOLTAGE_DIVIDER_RATIO
        return round(panel_voltage, 3)
