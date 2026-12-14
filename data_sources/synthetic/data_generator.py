"""
Synthetic data generator for system testing, training, and evaluation
Generates realistic sensor data for all 6 sensors with optional degradation
"""

import numpy as np
import logging
from datetime import datetime
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)


class SyntheticDataGenerator:
    """
    Generate realistic sensor data simulating 6 sensors with state evolution

    Sensors generated:
    1. Temperature (T_m) - Internal cold box temperature
    2. Humidity (H) - Internal moisture level
    3. Vibration (V) - Mechanical degradation indicator
    4. Current (I_p) - Peltier current draw
    5. Ambient Temperature (T_amb) - External environment
    6. Door (D) - Door open/closed status
    """

    def __init__(self, config: dict, scenario: str = 'normal', degradation_rate: float = 0.0):
        """
        Initialize synthetic generator

        Args:
            config: System configuration
            scenario: 'normal', 'fault', 'stress', 'degradation'
            degradation_rate: Health degradation per sample (0.0-1.0)
        """
        self.config = config
        self.scenario = scenario
        self.degradation_rate = degradation_rate
        self.t = 0

        # State initialization
        self.temperature = config['control']['target_temperature_c']
        self.humidity = 50.0
        self.vibration_magnitude = 0.0  # m/s²
        self.current = 2.0
        self.ambient_temp = 25.0
        self.door_is_open = False
        self.health_index = 1.0  # 1=new, 0.3=critical

        # State history for derivative calculations
        self.temp_history = [self.temperature] * 10
        self.vibration_history = [0.0] * 10
        self.current_history = [self.current] * 10

        logger.info(f"SyntheticDataGenerator: scenario={scenario}, degradation={degradation_rate}")

    def generate(self) -> Dict[str, Any]:
        """Generate one timestep of synthetic sensor data for all 6 sensors"""
        self.t += 1

        # Select scenario
        if self.scenario == 'normal':
            data = self._generate_normal()
        elif self.scenario == 'fault':
            data = self._generate_fault()
        elif self.scenario == 'stress':
            data = self._generate_stress()
        elif self.scenario == 'degradation':
            data = self._generate_degradation()
        else:
            data = self._generate_normal()

        # Add degradation tracking
        self.health_index = max(0.3, self.health_index - self.degradation_rate)
        data['health_index'] = self.health_index

        return data

    def _generate_normal(self) -> Dict[str, Any]:
        """Normal operation: stable temperatures, low vibration, minimal degradation"""
        # Temperature: small oscillations around setpoint
        noise_temp = np.random.normal(0, 0.1)
        self.temperature = self.config['control']['target_temperature_c'] + noise_temp

        # Humidity: stable with small variations
        noise_humidity = np.random.normal(0, 1.0)
        self.humidity = 50.0 + noise_humidity

        # Vibration: minimal, low-frequency background noise
        self.vibration_magnitude = 0.05 + 0.02 * np.sin(self.t * 0.01)

        # Current: oscillating based on load
        self.current = 2.0 + 0.3 * np.sin(self.t * 0.05)

        # Ambient: constant or slow drift
        self.ambient_temp = 25.0 + np.random.normal(0, 0.5)

        # Door: closed (normal operation)
        self.door_is_open = False

        return {
            'timestamp': datetime.now().isoformat(),
            'scenario': 'normal',
            'measurement_vector': {
                'T_m': float(self.temperature),           # Sensor 1: Internal temp
                'H': float(max(0, min(100, self.humidity))),  # Sensor 2: Humidity
                'V': float(self.vibration_magnitude),      # Sensor 3: Vibration
                'I_p': float(max(0, self.current)),        # Sensor 4: Current
                'T_amb': float(self.ambient_temp),         # Sensor 5: Ambient
                'D': 0 if not self.door_is_open else 1     # Sensor 6: Door (0=closed, 1=open)
            },
            'derivatives': {
                'dT_dt': float(self.temperature - np.mean(self.temp_history[-5:])),
                'dV_dt': float(self.vibration_magnitude - np.mean(self.vibration_history[-5:]))
            }
        }

    def _generate_fault(self) -> Dict[str, Any]:
        """Fault scenario: progressive degradation (door left open, rising temps)"""
        # Temperature: progressive increase
        self.temperature = self.config['control']['target_temperature_c'] + (self.t * 0.05)

        # Humidity: rapid increase (moisture ingress)
        self.humidity = 50.0 + (self.t * 0.3)

        # Vibration: low but increasing with stress
        self.vibration_magnitude = 0.1 + (self.t * 0.002)

        # Current: increasing to compensate for higher temperatures
        self.current = 2.0 + (self.t * 0.01)

        # Ambient: constant (outdoor environment)
        self.ambient_temp = 25.0

        # Door: OPEN (fault condition)
        self.door_is_open = True

        # Update history
        self.temp_history.append(self.temperature)
        self.temp_history.pop(0)
        self.vibration_history.append(self.vibration_magnitude)
        self.vibration_history.pop(0)

        return {
            'timestamp': datetime.now().isoformat(),
            'scenario': 'fault',
            'measurement_vector': {
                'T_m': float(self.temperature),
                'H': float(max(0, min(100, self.humidity))),
                'V': float(self.vibration_magnitude),
                'I_p': float(max(0, self.current)),
                'T_amb': float(self.ambient_temp),
                'D': 1  # Door open (fault indicator)
            },
            'derivatives': {
                'dT_dt': float((self.temp_history[-1] - self.temp_history[0]) / len(self.temp_history)),
                'dV_dt': float(self.vibration_magnitude - np.mean(self.vibration_history[:5]))
            }
        }

    def _generate_stress(self) -> Dict[str, Any]:
        """Stress test: rapid thermal cycling and vibration spikes"""
        # Temperature: large sinusoidal oscillation (thermal cycling stress)
        self.temperature = self.config['control']['target_temperature_c'] + 3.0 * np.sin(self.t * 0.1)

        # Humidity: wild swings
        self.humidity = 50.0 + 25.0 * np.sin(self.t * 0.08)

        # Vibration: large spikes (bearing stress, thermal stress)
        self.vibration_magnitude = 0.3 + 0.4 * np.abs(np.sin(self.t * 0.15))

        # Current: rapid fluctuations (thermal cycling load)
        self.current = 2.5 + 1.5 * np.abs(np.sin(self.t * 0.12))

        # Ambient: slow drift
        self.ambient_temp = 25.0 + 2.0 * np.sin(self.t * 0.02)

        # Door: mostly closed but occasional opens
        self.door_is_open = (self.t % 100) < 10

        # Update history
        self.temp_history.append(self.temperature)
        self.temp_history.pop(0)
        self.vibration_history.append(self.vibration_magnitude)
        self.vibration_history.pop(0)

        return {
            'timestamp': datetime.now().isoformat(),
            'scenario': 'stress',
            'measurement_vector': {
                'T_m': float(self.temperature),
                'H': float(max(0, min(100, self.humidity))),
                'V': float(self.vibration_magnitude),
                'I_p': float(max(0, self.current)),
                'T_amb': float(self.ambient_temp),
                'D': 1 if self.door_is_open else 0
            },
            'derivatives': {
                'dT_dt': float((self.temperature - np.mean(self.temp_history[:5])) / 5.0),
                'dV_dt': float(self.vibration_magnitude - np.mean(self.vibration_history[:5]))
            }
        }

    def _generate_degradation(self) -> Dict[str, Any]:
        """
        Degradation scenario: progressive efficiency loss and mechanical wear.

        The 100-cycle synthetic experiment uses normalized accelerated
        test progression so that gradual degradation is observable within
        the short software-in-the-loop validation window.

        Physical health_index remains governed separately by
        self.degradation_rate and is not artificially overwritten here.
        """

        # Accelerated experiment progression:
        # 0.01 at cycle 1 -> 1.0 at cycle 100.
        # This represents progression through an accelerated
        # degradation test, NOT direct physical health loss.
        degradation_progress = min(1.0, self.t / 100.0)

        # Existing health-derived wear is retained separately.
        health_wear = max(0.0, 1.0 - self.health_index)

        # Temperature: cooling efficiency gradually deteriorates.
        self.temperature = (
            self.config['control']['target_temperature_c']
            + 1.2 * degradation_progress
            + 0.05 * np.sin(self.t * 0.05)
        )

        # Humidity: gradual seal/environmental deterioration.
        self.humidity = (
            50.0
            + 8.0 * degradation_progress
            + 0.5 * np.sin(self.t * 0.04)
        )

        # Vibration: progressive mechanical/bearing deterioration.
        self.vibration_magnitude = (
            0.10
            + 0.22 * degradation_progress
            + 0.01 * np.sin(self.t * 0.05)
            + 0.10 * health_wear
        )

        # Current: increasing electrical effort as cooling efficiency falls.
        self.current = (
            2.0
            + 0.8 * degradation_progress
            + 0.05 * np.sin(self.t * 0.04)
            + 0.10 * health_wear
        )

        # Ambient remains nominal with small variation.
        self.ambient_temp = 25.0 + np.random.normal(0, 0.2)

        # Door remains closed so degradation is not confused with a door fault.
        self.door_is_open = False

        # Update histories.
        self.temp_history.append(self.temperature)
        self.temp_history.pop(0)

        self.vibration_history.append(self.vibration_magnitude)
        self.vibration_history.pop(0)

        self.current_history.append(self.current)
        self.current_history.pop(0)

        # Derivatives / trends.
        dT_dt = (
            self.temp_history[-1] - self.temp_history[0]
        ) / max(1, len(self.temp_history) - 1)

        dV_dt = (
            self.vibration_history[-1] - self.vibration_history[0]
        ) / max(1, len(self.vibration_history) - 1)

        dI_dt = (
            self.current_history[-1] - self.current_history[0]
        ) / max(1, len(self.current_history) - 1)

        return {
            'timestamp': datetime.now().isoformat(),
            'scenario': 'degradation',
            'measurement_vector': {
                'T_m': float(self.temperature),
                'H': float(max(0, min(100, self.humidity))),
                'V': float(self.vibration_magnitude),
                'I_p': float(max(0, self.current)),
                'T_amb': float(self.ambient_temp),
                'D': 0
            },
            'derivatives': {
                'dT_dt': float(dT_dt),
                'dV_dt': float(dV_dt),
                'dI_dt': float(dI_dt)
            },
            'degradation_indicator': {
                'test_progress': float(degradation_progress),
                'health_based_wear': float(health_wear),
                'bearing_wear_estimate': float(degradation_progress),
                'efficiency_loss': float(0.15 * degradation_progress)
            }
        }

    def reset(self):
        """Reset generator state"""
        self.t = 0
        self.temperature = self.config['control']['target_temperature_c']
        self.humidity = 50.0
        self.vibration_magnitude = 0.0
        self.current = 2.0
        self.ambient_temp = 25.0
        self.door_is_open = False
        self.health_index = 1.0
        self.temp_history = [self.temperature] * 10
        self.vibration_history = [0.0] * 10
        self.current_history = [self.current] * 10
        logger.info("SyntheticDataGenerator reset")
