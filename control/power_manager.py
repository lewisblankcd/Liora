"""Power consumption tracking and optimization"""

import logging
from typing import Dict, Any

logger = logging.getLogger(__name__)


class PowerManager:
    """Monitor and optimize power consumption"""

    def __init__(self, config: dict):
        self.config = config
        self.nominal_voltage = 12.0
        self.max_current = config['control'].get('max_current_a', 5.0)
        self.max_power = self.nominal_voltage * self.max_current

        self.total_energy_wh = 0.0
        self.peak_power = 0.0

        logger.info(f"PowerManager initialized, max power: {self.max_power:.1f}W")

    def compute_power(self, duty_cycle: float, current: float, voltage: float) -> float:
        """Compute instantaneous power (W)"""
        return duty_cycle * current * voltage

    def update_stats(self, power: float, dt: float = 0.1):
        """Update energy and peak tracking"""
        energy_wh = (power / 3600.0) * dt  # W * s / 3600 = Wh
        self.total_energy_wh += energy_wh
        self.peak_power = max(self.peak_power, power)

    def get_power_margin(self, current_power: float) -> float:
        """Get available power margin (0-1)"""
        margin = (self.max_power - current_power) / self.max_power
        return max(0.0, min(1.0, margin))

    def check_limits(self, duty_cycle: float, current: float, voltage: float) -> Dict[str, Any]:
        """Check if operation within limits"""
        power = self.compute_power(duty_cycle, current, voltage)

        violations = []
        if current > self.max_current:
            violations.append('overcurrent')
        if power > self.max_power:
            violations.append('overpower')
        if voltage < 10.0:
            violations.append('low_voltage')

        return {
            'power_w': power,
            'margin': self.get_power_margin(power),
            'violations': violations,
            'safe': len(violations) == 0
        }

    def get_summary(self) -> Dict[str, float]:
        """Get power consumption summary"""
        return {
            'total_energy_wh': self.total_energy_wh,
            'peak_power_w': self.peak_power,
            'avg_power_w': self.total_energy_wh / 24.0 if self.total_energy_wh > 0 else 0.0  # Rough estimate
        }

    def reset(self):
        """Reset stats"""
        self.total_energy_wh = 0.0
        self.peak_power = 0.0
