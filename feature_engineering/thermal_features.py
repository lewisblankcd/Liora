"""Thermal features derived from the LIORA six-sensor measurement vector."""

import logging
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


class ThermalFeatures:
    """Extract temperature/humidity dynamics from either edge or canonical sensor keys."""

    def __init__(self, dt: float = 0.1, target_temp: float = 4.0):
        self.dt = dt
        self.target_temp = target_temp
        self.prev_temperature = None
        self.prev_humidity = None
        logger.info("ThermalFeatures initialized")

    def extract(self, sensor_data: Dict[str, float]) -> Dict[str, float]:
        temp = _value(sensor_data, "T_m", "temperature_c", "temperature", default=self.target_temp)
        humidity = _value(sensor_data, "H", "humidity_percent", "humidity", default=50.0)

        dT_dt = 0.0 if self.prev_temperature is None else (temp - self.prev_temperature) / self.dt
        dH_dt = 0.0 if self.prev_humidity is None else (humidity - self.prev_humidity) / self.dt
        signed_error = temp - self.target_temp  # positive => box too warm => more cooling required

        self.prev_temperature = temp
        self.prev_humidity = humidity

        return {
            "dT_dt": float(dT_dt),
            "dH_dt": float(dH_dt),
            "thermal_load": float(0.7 * temp + 0.3 * humidity),
            "temp_error": float(signed_error),
            "abs_temp_error": float(abs(signed_error)),
            "temperature_c": float(temp),
            "humidity_percent": float(humidity),
        }

    def reset(self):
        self.prev_temperature = None
        self.prev_humidity = None
