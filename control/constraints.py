"""Control constraints: temperature, current, voltage limits"""

import logging
from typing import Dict, Tuple

logger = logging.getLogger(__name__)


class ControlConstraints:
    """Enforce hard operational limits"""

    def __init__(self, config: dict):
        self.control_config = config['control']
        self.peltier_config = config['peltier']

        # Temperature limits
        self.t_min = self.control_config.get('min_temperature_c', 0.0)
        self.t_max = self.control_config.get('max_temperature_c', 8.0)
        self.t_target = self.control_config.get('target_temperature_c', 4.0)

        # Electrical limits
        self.i_max = self.control_config.get('max_current_a', 5.0)
        self.v_min = 10.0  # 12V nominal, min 10V
        self.v_max = 14.0  # 12V nominal, max 14V

        # Control bounds
        self.u_min = self.peltier_config.get('min_duty_cycle', 0.0)
        self.u_max = self.peltier_config.get('max_duty_cycle', 1.0)

        logger.info("ControlConstraints initialized")

    def validate(self, control_signal: float, sensor_data: Dict[str, float]) -> Tuple[float, bool]:
        """
        Validate and constrain control signal

        Returns:
            (constrained_signal, is_valid)
        """
        constrained_u = control_signal
        violations = []

        # Enforce control signal bounds
        constrained_u = max(self.u_min, min(self.u_max, constrained_u))

        # Check temperature bounds
        temp = sensor_data.get('temperature_c', self.t_target)
        if temp < self.t_min:
            violations.append('too_cold')
            # Reduce cooling if too cold
            constrained_u = min(constrained_u, 0.3)
        elif temp > self.t_max:
            violations.append('too_hot')
            # Increase cooling if too hot
            constrained_u = max(constrained_u, 0.7)

        # Check current limit
        current = sensor_data.get('current_a', 0.0)
        if current > self.i_max:
            violations.append('overcurrent')
            # Reduce duty to limit current
            constrained_u *= 0.8

        # Check voltage
        voltage = sensor_data.get('voltage_v', 12.0)
        if voltage < self.v_min:
            violations.append('low_voltage')
            constrained_u *= 0.5
        elif voltage > self.v_max:
            violations.append('overvoltage')

        is_valid = len(violations) == 0

        if violations:
            logger.warning(f"Constraint violations: {violations}")

        return constrained_u, is_valid

    def get_safe_control(self, desired: float, sensor_data: Dict[str, float]) -> float:
        """Get safe control signal respecting all constraints"""
        constrained, _ = self.validate(desired, sensor_data)
        return constrained

    def get_limits(self) -> Dict[str, Tuple[float, float]]:
        """Get all operational limits"""
        return {
            'temperature_c': (self.t_min, self.t_max),
            'current_a': (0.0, self.i_max),
            'voltage_v': (self.v_min, self.v_max),
            'control_signal': (self.u_min, self.u_max)
        }
