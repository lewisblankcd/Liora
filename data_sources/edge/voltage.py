"""Voltage monitoring sensor"""

import logging

logger = logging.getLogger(__name__)


class VoltageSensor:
    """ADC-based voltage monitor"""

    def __init__(self, config: dict):
        # Config is already the voltage sensor config (not the full config)
        self.config = config
        self.adc_channel = self.config.get('adc_channel', 1)
        self._last_value = 12.0

        try:
            import board
            import busio
            import adafruit_ads1x15.analog_in as AnalogIn
            from adafruit_ads1x15.ads1115 import ADS1115

            i2c = busio.I2C(board.SCL, board.SDA)
            self.ads = ADS1115(i2c)
            self.channel = AnalogIn.AnalogIn(self.ads, self.adc_channel)
            logger.info(f"Voltage sensor initialized on ADC channel {self.adc_channel}")
        except Exception as e:
            logger.warning(f"Voltage sensor hardware init failed: {e}")
            self.ads = None

    def read(self) -> float:
        """Read voltage in Volts"""
        try:
            if self.ads:
                voltage = self.channel.voltage
                self._last_value = voltage
                return voltage
            else:
                return self._last_value
        except Exception as e:
            logger.error(f"Voltage sensor read error: {e}")
            return self._last_value

    def close(self):
        """Cleanup"""
        pass
