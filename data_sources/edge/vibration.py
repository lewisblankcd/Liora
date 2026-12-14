"""Vibration sensor driver for mechanical fault detection"""

import logging
import math
from typing import Dict, Any, Optional
from datetime import datetime

logger = logging.getLogger(__name__)


class VibrationSensor:
    """
    Vibration sensor for detecting mechanical degradation

    Detects:
    - Peltier module bearing wear
    - Compressor vibration anomalies
    - Structural resonance issues
    - Motor imbalance

    Hardware: MPU6050 or similar 3-axis accelerometer on I2C
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize vibration sensor"""
        self.config = config or {}
        self.i2c_address = self.config.get('i2c_address', 0x68)  # MPU6050 default
        self.i2c_bus = self.config.get('i2c_bus', 1)

        self.last_reading = None
        self.acceleration_history = []
        self.max_history = 1000

        # Vibration thresholds (in m/s²)
        self.normal_threshold = 0.5
        self.warning_threshold = 1.5
        self.critical_threshold = 3.0

        logger.info(f"VibrationSensor initialized on I2C bus {self.i2c_bus}, address 0x{self.i2c_address:02x}")

    def read(self) -> float:
        """
        Read 3-axis vibration and return magnitude (m/s²)

        Magnitude = sqrt(ax² + ay² + az²)
        """
        try:
            import smbus2

            bus = smbus2.SMBus(self.i2c_bus)

            # Read raw accelerometer data from MPU6050
            accel_data = bus.read_i2c_block_data(self.i2c_address, 0x3B, 6)

            # Convert to acceleration values (±2g range, 16-bit)
            ax = self._convert_raw_to_acceleration(accel_data[0:2])
            ay = self._convert_raw_to_acceleration(accel_data[2:4])
            az = self._convert_raw_to_acceleration(accel_data[4:6])

            # Calculate magnitude
            magnitude = math.sqrt(ax ** 2 + ay ** 2 + az ** 2)

            self.last_reading = {
                'timestamp': datetime.now().isoformat(),
                'ax_m_s2': ax,
                'ay_m_s2': ay,
                'az_m_s2': az,
                'magnitude_m_s2': magnitude,
                'status': self._get_vibration_status(magnitude)
            }

            self.acceleration_history.append(magnitude)
            if len(self.acceleration_history) > self.max_history:
                self.acceleration_history.pop(0)

            bus.close()
            return magnitude

        except Exception as e:
            logger.warning(f"Vibration sensor read error: {e}, using simulated value")
            return self._simulate_reading()

    def _convert_raw_to_acceleration(self, raw_bytes: list) -> float:
        """Convert raw 2-byte accelerometer data to m/s²"""
        raw_value = (raw_bytes[0] << 8) | raw_bytes[1]
        if raw_value & 0x8000:  # Handle negative values
            raw_value = raw_value - 65536
        # MPU6050 at ±2g range: 16384 LSB/g, 1g = 9.81 m/s²
        acceleration = (raw_value / 16384.0) * 9.81
        return acceleration

    def _get_vibration_status(self, magnitude: float) -> str:
        """Classify vibration level"""
        if magnitude < self.normal_threshold:
            return 'normal'
        elif magnitude < self.warning_threshold:
            return 'elevated'
        elif magnitude < self.critical_threshold:
            return 'warning'
        else:
            return 'critical'

    def _simulate_reading(self) -> float:
        """Simulate vibration reading for testing"""
        import random
        return round(random.uniform(0.1, 0.8), 3)

    def get_rms_vibration(self, window_size: int = 100) -> float:
        """Get RMS vibration over recent window"""
        if not self.acceleration_history:
            return 0.0

        recent = self.acceleration_history[-window_size:] if len(
            self.acceleration_history) >= window_size else self.acceleration_history
        if not recent:
            return 0.0

        mean_square = sum(x ** 2 for x in recent) / len(recent)
        rms = math.sqrt(mean_square)
        return rms

    def get_peak_vibration(self, window_size: int = 100) -> float:
        """Get peak vibration over recent window"""
        if not self.acceleration_history:
            return 0.0

        recent = self.acceleration_history[-window_size:] if len(
            self.acceleration_history) >= window_size else self.acceleration_history
        return max(recent) if recent else 0.0

    def get_vibration_trend(self) -> Dict[str, Any]:
        """Get vibration statistics and trend"""
        if len(self.acceleration_history) < 10:
            return {'status': 'insufficient_data'}

        recent = self.acceleration_history[-100:]
        rms = self.get_rms_vibration(100)
        peak = self.get_peak_vibration(100)
        mean = sum(recent) / len(recent)

        # Detect trend
        old_mean = sum(self.acceleration_history[-200:-100]) / 100 if len(self.acceleration_history) >= 200 else mean
        trend = 'increasing' if mean > old_mean else 'stable' if abs(mean - old_mean) < 0.05 else 'decreasing'

        return {
            'rms_m_s2': round(rms, 4),
            'peak_m_s2': round(peak, 4),
            'mean_m_s2': round(mean, 4),
            'trend': trend,
            'samples': len(self.acceleration_history)
        }

    def detect_anomaly(self, threshold_multiplier: float = 2.0) -> Dict[str, Any]:
        """Detect vibration anomalies based on statistical methods"""
        if len(self.acceleration_history) < 20:
            return {'anomaly_detected': False, 'reason': 'insufficient_history'}

        recent = self.acceleration_history[-50:]
        mean = sum(recent) / len(recent)
        variance = sum((x - mean) ** 2 for x in recent) / len(recent)
        std_dev = math.sqrt(variance)

        # Detect outliers (> mean + N*std_dev)
        threshold = mean + (threshold_multiplier * std_dev)
        latest_vibration = self.acceleration_history[-1]

        is_anomaly = latest_vibration > threshold

        return {
            'anomaly_detected': is_anomaly,
            'latest_vibration': round(latest_vibration, 4),
            'threshold': round(threshold, 4),
            'mean': round(mean, 4),
            'std_dev': round(std_dev, 4),
            'severity': 'critical' if latest_vibration > self.critical_threshold else 'warning' if is_anomaly else 'normal'
        }
