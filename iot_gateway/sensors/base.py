"""
Common sensor interface. Every sensor module implements _read_raw(), and
the base class wraps it so read() NEVER raises -- a failed reading
returns None instead of crashing the gateway loop (§5.12, §63).
"""
from abc import ABC, abstractmethod
from typing import Optional
import logging

logger = logging.getLogger("solardna.sensors")


class Sensor(ABC):
    name: str = "sensor"

    @abstractmethod
    def _read_raw(self) -> Optional[float]:
        ...

    def read(self) -> Optional[float]:
        try:
            return self._read_raw()
        except Exception as e:
            logger.warning("%s sensor read failed: %s", self.name, e)
            return None
