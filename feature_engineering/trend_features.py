"""Long-term trend features for degradation monitoring."""

import logging
import numpy as np
from collections import deque
from typing import Dict

logger = logging.getLogger(__name__)


def _value(data: Dict[str, float], *names: str, default: float = 0.0) -> float:
    for name in names:
        if name in data and data[name] is not None:
            try:
                return float(data[name])
            except (TypeError, ValueError):
                pass
    return float(default)


class TrendFeatures:
    def __init__(self, window_size: int = 100):
        self.window_size = window_size
        self.temperature_history = deque(maxlen=window_size)
        self.current_history = deque(maxlen=window_size)
        logger.info("TrendFeatures initialized with window_size=%s", window_size)

    def extract(self, sensor_data: Dict[str, float]) -> Dict[str, float]:
        temp = _value(sensor_data, "T_m", "temperature_c", "temperature", default=4.0)
        current = _value(sensor_data, "I_p", "current_a", "current", default=0.0)
        self.temperature_history.append(temp)
        self.current_history.append(current)
        if len(self.temperature_history) < 2:
            return {"temp_trend": 0.0, "temp_variance": 0.0, "current_trend": 0.0, "degradation_score": 0.0}
        x = np.arange(len(self.temperature_history), dtype=float)
        temps = np.asarray(self.temperature_history, dtype=float)
        currents = np.asarray(self.current_history, dtype=float)
        temp_trend = float(np.polyfit(x, temps, 1)[0])
        current_trend = float(np.polyfit(x, currents, 1)[0])
        temp_variance = float(np.var(temps))
        degradation = max(0.0, current_trend) * 100.0 + max(0.0, temp_variance - 1.0) * 0.1
        return {
            "temp_trend": temp_trend,
            "temp_variance": temp_variance,
            "current_trend": current_trend,
            "degradation_score": float(min(1.0, degradation)),
        }

    def reset(self):
        self.temperature_history.clear()
        self.current_history.clear()
