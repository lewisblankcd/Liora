"""Stream Router: Validates, timestamps, and routes sensor data from sources"""

import logging
from datetime import datetime
from typing import Dict, Any, Optional, List
import json

logger = logging.getLogger(__name__)


class StreamRouter:
    """
    Routes data from sensors through validation and timestamping

    Flow:
    Raw Sensor Data → Validate Ranges → Detect Anomalies → Queue → Return
    """

    def __init__(self, config: dict):
        """Initialize stream router with sensor constraints"""
        self.config = config
        self.sensor_config = config.get('sensors', {})

        # Sensor range constraints
        self.ranges = {
            'T_m': (self.sensor_config.get('temperature', {}).get('min', -5),
                   self.sensor_config.get('temperature', {}).get('max', 30)),
            'H': (0, 100),  # Humidity 0-100%
            'V': (0, 5),    # Vibration 0-5 m/s²
            'I_p': (0, 5),  # Current 0-5 A
            'T_amb': (-10, 50),  # Ambient -10 to 50°C
            'D': (0, 1)     # Door 0=closed, 1=open
        }

        # Anomaly detection history
        self.sensor_history = {key: [] for key in self.ranges.keys()}
        self.history_window = 10

        # Statistics for anomaly detection
        self.means = {key: 0 for key in self.ranges.keys()}
        self.stds = {key: 0.1 for key in self.ranges.keys()}

        logger.info("StreamRouter initialized")

    def process(self, raw_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Process raw sensor data: validate, detect anomalies, timestamp

        Returns:
        {
            'timestamp': ISO 8601,
            'valid': True/False,
            'measurement_vector': {...},
            'anomalies': [...],
            'warnings': [...]
        }
        """
        timestamp = datetime.now().isoformat()
        measurement_vector = raw_data.get('measurement_vector', {})

        result = {
            'timestamp': timestamp,
            'valid': True,
            'measurement_vector': {},
            'anomalies': [],
            'warnings': [],
            'scenario': raw_data.get('scenario', 'unknown')
        }

        # Validate each sensor
        for sensor_name, sensor_value in measurement_vector.items():
            if sensor_name not in self.ranges:
                result['warnings'].append(f"Unknown sensor: {sensor_name}")
                continue

            # Skip non-numeric values (dicts, strings, lists, etc)
            if isinstance(sensor_value, (dict, str, list)):
                result['warnings'].append(f"Sensor {sensor_name} has non-numeric value (type: {type(sensor_value).__name__}), skipping")
                continue

            # Try to convert to float
            try:
                sensor_value = float(sensor_value)
            except (ValueError, TypeError):
                result['warnings'].append(f"Sensor {sensor_name} value cannot be converted to float: {sensor_value}")
                continue

            min_val, max_val = self.ranges[sensor_name]

            # Check range violation
            if not (min_val <= sensor_value <= max_val):
                result['anomalies'].append({
                    'sensor': sensor_name,
                    'value': sensor_value,
                    'reason': f'Out of range [{min_val}, {max_val}]'
                })
                result['valid'] = False

            # Check for spikes (anomaly detection)
            if len(self.sensor_history[sensor_name]) >= self.history_window:
                mean = self.means[sensor_name]
                std = self.stds[sensor_name]
                z_score = abs((sensor_value - mean) / (std + 1e-6))

                if z_score > 3.0:  # 3-sigma rule
                    result['anomalies'].append({
                        'sensor': sensor_name,
                        'value': sensor_value,
                        'reason': f'Anomalous spike (z-score: {z_score:.2f})'
                    })

            # Add to history
            self.sensor_history[sensor_name].append(sensor_value)
            if len(self.sensor_history[sensor_name]) > self.history_window:
                self.sensor_history[sensor_name].pop(0)

            # Update statistics
            if len(self.sensor_history[sensor_name]) >= 5:
                values = self.sensor_history[sensor_name]
                self.means[sensor_name] = sum(values) / len(values)
                variance = sum((x - self.means[sensor_name])**2 for x in values) / len(values)
                self.stds[sensor_name] = variance ** 0.5

            result['measurement_vector'][sensor_name] = sensor_value

        # Add derivatives if available
        if 'derivatives' in raw_data:
            result['derivatives'] = raw_data['derivatives']

        # Log warnings
        if result['anomalies']:
            logger.warning(f"Anomalies detected: {result['anomalies']}")

        return result

    def validate_batch(self, data_list: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Process a batch of sensor data"""
        return [self.process(data) for data in data_list]

    def reset(self):
        """Reset history and statistics"""
        self.sensor_history = {key: [] for key in self.ranges.keys()}
        self.means = {key: 0 for key in self.ranges.keys()}
        self.stds = {key: 0.1 for key in self.ranges.keys()}
        logger.info("StreamRouter reset")
