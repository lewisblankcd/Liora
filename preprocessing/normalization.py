"""Normalization to [0,1] or [-1,1]"""

import logging
from typing import Dict, Any

logger = logging.getLogger(__name__)


class Normalizer:
    """Min-max and z-score normalization"""

    def __init__(self, config: dict):
        self.config = config
        self._normalize_enabled = config.get('preprocessing', {}).get('normalize', True)

        # Known bounds for each sensor
        self.bounds = {
            'temperature_c': (-20, 50),
            'humidity_percent': (0, 100),
            'current_a': (0, 10),
            'voltage_v': (9, 15),
            'T_m': (-20, 50),
            'H': (0, 100),
            'I_p': (0, 10),
            'V': (9, 15),
            'T_amb': (-20, 50),
            'D': (0, 1)
        }

        logger.info("Normalizer initialized")

    def normalize(self, sensor_data: Dict[str, float]) -> Dict[str, float]:
        """Min-max normalize each sensor to [0,1]"""

        if not self._normalize_enabled:
            return sensor_data

        normalized = {}

        for key, value in sensor_data.items():
            # Skip non-numeric values (dicts, strings, lists, etc)
            if value is None or isinstance(value, (dict, str, list)):
                normalized[key] = 0.0
                continue

            # Try to convert to float
            try:
                value = float(value)
            except (ValueError, TypeError):
                normalized[key] = 0.0
                continue

            if key in self.bounds:
                min_val, max_val = self.bounds[key]
                # Clip to bounds first
                clipped = max(min_val, min(max_val, value))
                # Normalize to [0, 1]
                normalized[key] = (clipped - min_val) / (max_val - min_val)
            else:
                # Pass through unknown keys as-is
                normalized[key] = value

        return normalized

    def denormalize(self, normalized_data: Dict[str, float]) -> Dict[str, float]:
        """Reverse normalization"""

        denormalized = {}

        for key, norm_value in normalized_data.items():
            if key in self.bounds:
                min_val, max_val = self.bounds[key]
                denormalized[key] = norm_value * (max_val - min_val) + min_val
            else:
                denormalized[key] = norm_value

        return denormalized
