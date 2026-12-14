"""Low-pass, EMA, and smoothing filters"""

import logging
from typing import Dict, Any
from scipy import signal

logger = logging.getLogger(__name__)


class FilteringEngine:
    """Multi-filter signal conditioning"""

    def __init__(self, config: dict):
        self.config = config
        self.filter_type = config['preprocessing'].get('filter_type', 'ema')
        self.ema_alpha = config['preprocessing'].get('ema_alpha', 0.3)

        # EMA state for each sensor
        self.ema_state = {
            'temperature_c': None,
            'humidity_percent': None,
            'current_a': None,
            'voltage_v': None
        }

        logger.info(f"FilteringEngine initialized with {self.filter_type} filter")

    def filter(self, sensor_data: Dict[str, Any]) -> Dict[str, float]:
        """Apply filtering to sensor data"""
        # Handle different sensor data formats
        if 'sensors' in sensor_data:
            sensors = sensor_data['sensors']
        elif 'measurement_vector' in sensor_data:
            sensors = sensor_data['measurement_vector']
        else:
            # Assume sensor_data itself contains the sensor values
            sensors = sensor_data

        filtered = {}

        for key, value in sensors.items():
            if value is None:
                filtered[key] = 0.0
                continue
            if self.filter_type == 'ema':
                filtered[key] = self._ema_filter(key, value)
            elif self.filter_type == 'lowpass':
                filtered[key] = self._lowpass_filter(value)
            else:
                filtered[key] = value

        return filtered

    def _ema_filter(self, key: str, value: float) -> float:
        """Exponential Moving Average filter"""
        # Initialize state for new keys dynamically
        if key not in self.ema_state:
            self.ema_state[key] = None

        if self.ema_state[key] is None:
            self.ema_state[key] = value
            return value

        filtered = (self.ema_alpha * value) + \
                   ((1 - self.ema_alpha) * self.ema_state[key])
        self.ema_state[key] = filtered
        return filtered

    def _lowpass_filter(self, value: float, cutoff: float = 0.1) -> float:
        """Simple first-order lowpass (for demo)"""
        # In real implementation, use scipy.signal
        return value  # Placeholder

    def reset(self):
        """Reset filter state"""
        for key in self.ema_state:
            self.ema_state[key] = None
