"""Performance metrics: RMSE, variance, confidence intervals"""

import logging
import numpy as np
from collections import deque
from typing import Dict, Tuple

logger = logging.getLogger(__name__)


class PerformanceMetrics:
    """Compute control performance metrics"""

    def __init__(self, window_size: int = 1000):
        self.window_size = window_size
        self.temperature_history = deque(maxlen=window_size)
        self.setpoint_history = deque(maxlen=window_size)
        self.error_history = deque(maxlen=window_size)

        logger.info(f"PerformanceMetrics initialized with window_size={window_size}")

    def update(self, actual_temp: float, setpoint_temp: float):
        """Update metrics with new measurement"""
        self.temperature_history.append(actual_temp)
        self.setpoint_history.append(setpoint_temp)
        error = actual_temp - setpoint_temp
        self.error_history.append(error)

    def get_rmse(self) -> float:
        """Root Mean Square Error"""
        if len(self.error_history) < 1:
            return 0.0
        return float(np.sqrt(np.mean(np.square(list(self.error_history)))))

    def get_mae(self) -> float:
        """Mean Absolute Error"""
        if len(self.error_history) < 1:
            return 0.0
        return float(np.mean(np.abs(list(self.error_history))))

    def get_variance(self) -> float:
        """Temperature variance"""
        if len(self.temperature_history) < 2:
            return 0.0
        return float(np.var(list(self.temperature_history)))

    def get_std_dev(self) -> float:
        """Standard deviation of temperature"""
        if len(self.temperature_history) < 2:
            return 0.0
        return float(np.std(list(self.temperature_history)))

    def get_confidence_interval(self, confidence: float = 0.95) -> Tuple[float, float]:
        """Confidence interval around mean temperature"""
        if len(self.temperature_history) < 2:
            temp = list(self.temperature_history)[0] if self.temperature_history else 0.0
            return (temp, temp)

        temps = list(self.temperature_history)
        mean = np.mean(temps)
        std = np.std(temps)
        n = len(temps)

        # Standard error
        se = std / np.sqrt(n)

        # Z-score for 95% CI
        z_score = 1.96 if confidence == 0.95 else 1.0
        margin = z_score * se

        return (mean - margin, mean + margin)

    def get_overshoot_ratio(self) -> float:
        """Ratio of measurements exceeding setpoint"""
        if not self.error_history:
            return 0.0

        errors = list(self.error_history)
        overshoots = sum(1 for e in errors if e > 0.1)  # > 0.1°C above setpoint
        return overshoots / len(errors) if errors else 0.0

    def get_summary(self) -> Dict[str, float]:
        """Get all metrics summary"""
        return {
            'rmse': self.get_rmse(),
            'mae': self.get_mae(),
            'variance': self.get_variance(),
            'std_dev': self.get_std_dev(),
            'overshoot_ratio': self.get_overshoot_ratio(),
            'samples': len(self.temperature_history)
        }

    def reset(self):
        """Clear all history"""
        self.temperature_history.clear()
        self.setpoint_history.clear()
        self.error_history.clear()
