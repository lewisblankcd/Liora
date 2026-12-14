"""Electrical features derived from LIORA sensor aliases."""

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


class ElectricalFeatures:
    def __init__(self):
        self.prev_current = None
        logger.info("ElectricalFeatures initialized")

    def extract(self, sensor_data: Dict[str, float]) -> Dict[str, float]:
        current = _value(sensor_data, "I_p", "current_a", "current", default=0.0)
        # The canonical six-sensor vector does not include supply voltage. Use an explicit
        # voltage reading when available; otherwise use the documented nominal 12 V rail.
        voltage = _value(sensor_data, "voltage_v", "supply_voltage_v", default=12.0)
        power = current * voltage
        dI_dt = 0.0 if self.prev_current is None else current - self.prev_current
        self.prev_current = current
        return {
            "power_w": float(power),
            "current_stress": float(current),
            "voltage_deviation": float(abs(voltage - 12.0) / 12.0),
            "current_spike": float(dI_dt),
            "peltier_efficiency": float(power / (current ** 2)) if current > 0.1 else 0.0,
            "current_a": float(current),
            "voltage_v": float(voltage),
        }

    def reset(self):
        self.prev_current = None
