"""Unified sensor readout manager"""

import logging
import time
from typing import Dict, Any
from datetime import datetime

from .temperature import TemperatureSensor
from .humidity import HumiditySensor
from .current import CurrentSensor
from .voltage import VoltageSensor
from .ambient_temp import TMP36Sensor
from .vibration import VibrationSensor

logger = logging.getLogger(__name__)


class DoorSensor:
    """Simple door sensor (open/closed binary)"""

    def __init__(self, config: dict):
        self.config = config
        self.gpio_pin = config.get('gpio_pin', 27)
        self.is_open = False

    def read(self) -> Dict[str, Any]:
        """Read door sensor status"""
        try:
            import RPi.GPIO as GPIO
            GPIO.setmode(GPIO.BCM)
            self.is_open = GPIO.input(self.gpio_pin)
            return {
                'is_open': bool(self.is_open),
                'status': 'open' if self.is_open else 'closed'
            }
        except:
            # Fallback: return last known state
            return {
                'is_open': self.is_open,
                'status': 'open' if self.is_open else 'closed'
            }


class SensorManager:
    """
    Orchestrates all 6 SENSOR reads with timestamps

    Sensors (from IoT Architecture and DFMEA analysis):
    1. Temperature (T_m) - Internal cold box temperature (DHT22/TMP36)
    2. Humidity (H) - Internal moisture level (DHT22)
    3. Vibration (V) - Mechanical degradation detection (MPU6050) ← CRITICAL FOR DFMEA
    4. Current (I_p) - Peltier current draw (ACS712)
    5. Ambient Temperature (T_amb) - External environment (TMP36)
    6. Door (D) - Door open/closed status (Digital switch)

    Measurement vector: yt = [T_m, H, V, I_p, T_amb, D]^T
    """

    def __init__(self, config: dict):
        self.config = config

        # Initialize all 6 sensors
        self.temperature = TemperatureSensor(config.get('sensors', {}).get('temperature', {}))
        self.humidity = HumiditySensor(config.get('sensors', {}).get('humidity', {}))
        self.vibration = VibrationSensor(config.get('sensors', {}).get('vibration', {}))
        self.current = CurrentSensor(config.get('sensors', {}).get('current', {}))
        ambient_config = config.get('sensors', {}).get('ambient_temp', {})
        self.ambient_temp = TMP36Sensor(
            adc_pin=ambient_config.get('adc_pin', 0),
            vref=ambient_config.get('vref', 3.3),
            resolution=ambient_config.get('resolution', 4096),
            sensor_id=ambient_config.get('sensor_id', 'TMP36_EXT')
        )
        self.door = DoorSensor(config.get('sensors', {}).get('door', {}))

        logger.info("SensorManager initialized with all 6 sensors: T_m, H, V, I_p, T_amb, D")

    def read_all_sensors(self) -> Dict[str, Any]:
        """
        Read all 6 enabled sensors and return timestamped data
        Returns measurement vector: yt = [T_m, H, V, I_p, T_amb, D]^T
        """
        timestamp = datetime.now().isoformat()

        data = {
            'timestamp': timestamp,
            'measurement_vector': {}  # yt = [T_m, H, V, I_p, T_amb, D]^T
        }

        # SENSOR 1: Internal Temperature (T_m)
        if self.config.get('sensors', {}).get('temperature', {}).get('enabled', True):
            temp_reading = self.temperature.read()
            data['measurement_vector']['T_m'] = temp_reading
            data['temperature_c'] = temp_reading

        # SENSOR 2: Humidity (H)
        if self.config.get('sensors', {}).get('humidity', {}).get('enabled', True):
            humidity_reading = self.humidity.read()
            data['measurement_vector']['H'] = humidity_reading
            data['humidity_percent'] = humidity_reading

        # SENSOR 3: Vibration (V) - CRITICAL FOR MECHANICAL DEGRADATION DETECTION
        if self.config.get('sensors', {}).get('vibration', {}).get('enabled', True):
            vibration_reading = self.vibration.read()
            data['measurement_vector']['V'] = vibration_reading
            data['vibration_m_s2'] = vibration_reading
            # Also include vibration diagnostics
            data['vibration_status'] = self.vibration._get_vibration_status(vibration_reading)
            data['vibration_trend'] = self.vibration.get_vibration_trend()
            data['vibration_anomaly'] = self.vibration.detect_anomaly()

        # SENSOR 4: Current (I_p)
        if self.config.get('sensors', {}).get('current', {}).get('enabled', True):
            current_reading = self.current.read()
            data['measurement_vector']['I_p'] = current_reading
            data['current_a'] = current_reading

        # SENSOR 5: Ambient Temperature (T_amb)
        if self.config.get('sensors', {}).get('ambient_temp', {}).get('enabled', True):
            ambient_result = self.ambient_temp.read_temperature()
            ambient_reading = ambient_result.temperature if hasattr(ambient_result, 'temperature') else ambient_result
            data['measurement_vector']['T_amb'] = ambient_reading
            data['ambient_temp_c'] = ambient_reading

        # SENSOR 6: Door Status (D)
        if self.config.get('sensors', {}).get('door', {}).get('enabled', True):
            door_reading = self.door.read()
            data['measurement_vector']['D'] = door_reading
            data['door_status'] = door_reading

        return data

    def get_measurement_vector(self) -> Dict[str, float]:
        """Get just the measurement vector yt for state estimation"""
        readings = self.read_all_sensors()
        return readings.get('measurement_vector', {})

    # Convenience methods for backward compatibility
    def read_temperature(self) -> float:
        """Get internal temperature"""
        return self.temperature.read()

    def read_humidity(self) -> float:
        """Get internal humidity"""
        return self.humidity.read()

    def read_current(self) -> float:
        """Get Peltier current"""
        return self.current.read()

    def read_ambient_temperature(self) -> float:
        """Get ambient temperature"""
        return self.ambient_temp.read()

    def read_door_status(self) -> Dict[str, Any]:
        """Get door status"""
        return self.door.read()

    def read_vibration(self) -> float:
        """Get vibration magnitude in m/s²"""
        return self.vibration.read()

    def get_vibration_diagnostics(self) -> Dict[str, Any]:
        """Get detailed vibration diagnostics"""
        return {
            'trend': self.vibration.get_vibration_trend(),
            'anomaly': self.vibration.detect_anomaly(),
            'rms': self.vibration.get_rms_vibration(),
            'peak': self.vibration.get_peak_vibration()
        }

    def close(self):
        """Clean shutdown"""
        logger.info("SensorManager closed")
