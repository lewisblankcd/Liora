"""Peltier module PWM control and safety"""

import logging
import time
from typing import Optional

logger = logging.getLogger(__name__)


class PeltierController:
    """PWM control for Peltier cooling element"""

    def __init__(self, config: dict):
        self.config = config['peltier']
        self.pwm_pin = self.config.get('pwm_pin', 18)
        self.pwm_frequency = self.config.get('pwm_frequency_hz', 1000)
        self.min_duty = self.config.get('min_duty_cycle', 0.0)
        self.max_duty = self.config.get('max_duty_cycle', 1.0)

        self._current_duty = 0.0
        self._pwm = None

        self._init_pwm()
        logger.info(f"PeltierController initialized on GPIO {self.pwm_pin}")

    def _init_pwm(self):
        """Initialize PWM hardware"""
        try:
            import RPi.GPIO as GPIO
            GPIO.setmode(GPIO.BCM)
            GPIO.setup(self.pwm_pin, GPIO.OUT)
            self._pwm = GPIO.PWM(self.pwm_pin, self.pwm_frequency)
            self._pwm.start(0)
            logger.info(f"PWM initialized on pin {self.pwm_pin} @ {self.pwm_frequency} Hz")
        except Exception as e:
            logger.warning(f"Hardware PWM init failed: {e}, using software PWM simulation")
            self._pwm = None

    def apply_control(self, duty_cycle: float):
        """
        Apply PWM control signal to Peltier

        Args:
            duty_cycle: [0, 1] where 0=off, 1=full power
        """
        # Ensure duty_cycle is numeric
        if not isinstance(duty_cycle, (int, float)):
            logger.warning(f"Invalid duty_cycle type: {type(duty_cycle)}, defaulting to 0.0")
            duty_cycle = 0.0

        # Clamp to safe bounds
        duty_cycle = max(self.min_duty, min(self.max_duty, duty_cycle))

        # Convert to percentage for PWM
        pwm_percent = duty_cycle * 100.0

        try:
            if self._pwm:
                self._pwm.ChangeDutyCycle(pwm_percent)
                self._current_duty = duty_cycle
                logger.debug(f"Peltier control applied: {pwm_percent:.1f}%")
            else:
                # Software PWM simulation
                self._current_duty = duty_cycle
                logger.debug(f"Peltier control (simulated): {pwm_percent:.1f}%")
        except Exception as e:
            logger.error(f"PWM control error: {e}")

    def get_current_duty(self) -> float:
        """Get current duty cycle"""
        return self._current_duty

    def safe_shutdown(self):
        """Safe shutdown: ramp down and turn off"""
        try:
            # Ramp down over 100ms
            for i in range(10):
                duty = self._current_duty * (1.0 - i / 10.0)
                self.apply_control(duty)
                time.sleep(0.01)

            # Final shutdown
            self.apply_control(0.0)

            if self._pwm:
                import RPi.GPIO as GPIO
                self._pwm.stop()
                GPIO.cleanup(self.pwm_pin)

            logger.info("Peltier safely shut down")
        except Exception as e:
            logger.error(f"Shutdown error: {e}")
