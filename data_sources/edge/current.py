"""Current sensor (ACS712) - Peltier health proxy"""

import logging
from typing import Optional

logger = logging.getLogger(__name__)


class CurrentSensor:
    """ACS712 Hall-effect current sensor"""

    def __init__(self, config: dict):
        # Config is already the current sensor config (not the full config)
        self.config = config
        self.gpio_pin = self.config.get('gpio_pin', 14)
        self.sensor_type = self.config.get('type', 'ACS712')
        self.sensitivity_mv_a = self.config.get('sensitivity_mv_a', 185)
        self.adc_channel = self.config.get('adc_channel', 0)
        self._last_value = 0.0

        try:
            import board
            import busio
            import adafruit_ads1x15.analog_in as AnalogIn
            from adafruit_ads1x15.ads1115 import ADS1115

            i2c = busio.I2C(board.SCL, board.SDA)
            self.ads = ADS1115(i2c)
            self.channel = AnalogIn.AnalogIn(self.ads, self.adc_channel)
            logger.info(f"Current sensor initialized on ADC channel {self.adc_channel}")
        except Exception as e:
            logger.warning(f"Current sensor hardware init failed: {e}")
            self.ads = None

    def read(self) -> float:
        """Read current in Amperes"""
        try:
            if self.ads:
                # Read ADC voltage, convert to current
                voltage_mv = self.channel.voltage * 1000  # V to mV
                current_a = voltage_mv / self.sensitivity_mv_a
                self._last_value = max(0, current_a)  # No negative current
                return self._last_value
            else:
                return self._last_value
        except Exception as e:
            logger.error(f"Current sensor read error: {e}")
            return self._last_value

    def close(self):
        """Cleanup"""
        pass
