"""Internal temperature sensor interface"""

import logging
from typing import Optional

logger = logging.getLogger(__name__)


class TemperatureSensor:
    """DHT22 / DS18B20 temperature sensor"""

    def __init__(self, config: dict):
        # Config is already the temperature sensor config (not the full config)
        self.config = config
        self.gpio_pin = self.config.get('gpio_pin', 4)
        self.sensor_type = self.config.get('type', 'DHT22')
        self._last_value = 20.0  # Fallback

        try:
            if self.sensor_type == 'DHT22':
                import Adafruit_DHT
                self.sensor = Adafruit_DHT.DHT22
            else:
                logger.warning(f"Unknown temperature sensor type: {self.sensor_type}")
                self.sensor = None
        except ImportError:
            logger.warning("DHT library not available, using mock sensor")
            self.sensor = None

    def read(self) -> float:
        """Read temperature in Celsius"""
        try:
            if self.sensor:
                import Adafruit_DHT
                humidity, temperature = Adafruit_DHT.read_retry(self.sensor, self.gpio_pin)
                if temperature is not None:
                    self._last_value = temperature
                    return temperature
            else:
                # Fallback to previous value
                return self._last_value
        except Exception as e:
            logger.error(f"Temperature sensor read error: {e}")
            return self._last_value

    def close(self):
        """Cleanup"""
        pass
