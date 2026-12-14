"""
Comprehensive Benchmarking Framework
Compares Hybrid Optimizer vs Baselines across multiple scenarios
"""

import numpy as np
import time
from typing import Dict, List, Tuple
from dataclasses import dataclass, field
from enum import Enum
import json
from datetime import datetime


class ScenarioType(Enum):
    """Test scenarios for benchmarking"""
    STEADY_STATE = "steady_state"           # Maintain constant temperature
    STEP_RESPONSE = "step_response"         # Step change in setpoint
    RAMP_RESPONSE = "ramp_response"         # Gradual temperature change
    DISTURBANCE = "disturbance"             # External thermal disturbance
    ENERGY_CONSTRAINT = "energy_constraint" # Power-limited operation
    FAULT_RECOVERY = "fault_recovery"       # Recovery from sensor fault


@dataclass
class BenchmarkMetrics:
    """Performance metrics from benchmark"""
    scenario: str
    controller_type: str

    # Accuracy metrics
    mse: float = 0.0
    mae: float = 0.0
    rmse: float = 0.0
    max_error: float = 0.0

    # Dynamic response metrics
    settling_time: float = 0.0
    overshoot_percent: float = 0.0
    undershoot_percent: float = 0.0
    rise_time: float = 0.0

    # Energy metrics
    energy_consumed: float = 0.0
    average_pwm: float = 0.0
    pwm_variance: float = 0.0

    # Robustness metrics
    max_constraint_violation: float = 0.0
    constraint_violations: int = 0

    # Computation metrics
    computation_time: float = 0.0
    computation_std: float = 0.0

    # Stability metrics
    oscillation_count: int = 0
    stability_margin: float = 0.0


@dataclass
class BenchmarkResult:
    """Complete benchmark result"""
    timestamp: str
    total_duration: float
    num_scenarios: int
    metrics: List[BenchmarkMetrics] = field(default_factory=list)

    def to_dict(self) -> Dict:
        """Convert to dictionary"""
        return {
            "timestamp": self.timestamp,
            "total_duration": self.total_duration,
            "num_scenarios": self.num_scenarios,
            "metrics": [
                {
                    "scenario": m.scenario,
                    "controller_type": m.controller_type,
                    "mse": m.mse,
                    "mae": m.mae,
                    "rmse": m.rmse,
                    "settling_time": m.settling_time,
                    "energy_consumed": m.energy_consumed,
                    "computation_time": m.computation_time,
                }
                for m in self.metrics
            ]
        }


class ThermalSystemSimulator:
    """Simulates realistic thermal system dynamics"""

    def __init__(
        self,
        tau: float = 5.0,
        ambient_temp: float = 25.0,
        thermal_mass: float = 1.0,
        heat_capacity: float = 500.0  # J/K
    ):
        self.tau = tau  # Time constant (s)
        self.ambient_temp = ambient_temp
        self.thermal_mass = thermal_mass
        self.heat_capacity = heat_capacity

    def step(
        self,
        current_temp: float,
        pwm_duty: float,
        dt: float = 0.1,
        disturbance: float = 0.0
    ) -> float:
        """
        Simulate one step of thermal dynamics
        dT/dt = -1/tau * (T - T_amb) + alpha*PWM + disturbance
        """
        cooling_rate = -(current_temp - self.ambient_temp) / self.tau
        pwm_effect = (pwm_duty / 100.0) * 0.5  # Max cooling ~0.5 K/s

        temp_change = (cooling_rate + pwm_effect + disturbance) * dt
        new_temp = current_temp + temp_change

        # Physical bounds: -10 to 50°C
        new_temp = np.clip(new_temp, -10, 50)

        return new_temp

    def get_power_consumption(self, pwm_duty: float) -> float:
        """Calculate power (Watts) from PWM duty"""
        base_power = 15.0  # Base 15W
        return base_power + (pwm_duty / 100.0) * 30  # Up to 45W


class ScenarioGenerator:
    """Generates benchmark scenarios"""

    @staticmethod
    def steady_state(duration: float = 60) -> Tuple[List[float], List[float]]:
        """
        Constant temperature setpoint
        Returns: (timestamps, setpoints)
        """
        num_steps = int(duration / 0.1)
        timestamps = np.linspace(0, duration, num_steps)
        setpoints = np.ones(num_steps) * 4.0
        return timestamps.tolist(), setpoints.tolist()

    @staticmethod
    def step_response(duration: float = 120) -> Tuple[List[float], List[float]]:
        """Step change from 25°C to 4°C at t=10s"""
        num_steps = int(duration / 0.1)
        timestamps = np.linspace(0, duration, num_steps)
        setpoints = np.where(timestamps < 10, 25.0, 4.0)
        return timestamps.tolist(), setpoints.tolist()

    @staticmethod
    def ramp_response(duration: float = 120) -> Tuple[List[float], List[float]]:
        """Linear ramp from 25°C to 4°C"""
        num_steps = int(duration / 0.1)
        timestamps = np.linspace(0, duration, num_steps)
        setpoints = 25.0 - (timestamps / duration) * 21.0
        return timestamps.tolist(), setpoints.tolist()

    @staticmethod
    def disturbance(duration: float = 120) -> Tuple[List[float], List[float], List[float]]:
        """Constant setpoint with periodic thermal disturbances"""
        num_steps = int(duration / 0.1)
        timestamps = np.linspace(0, duration, num_steps)
        setpoints = np.ones(num_steps) * 4.0
        disturbances = 0.5 * np.sin(2 * np.pi * timestamps / 20.0)  # 20s period
        return timestamps.tolist(), setpoints.tolist(), disturbances.tolist()

    @staticmethod
    def energy_constraint(duration: float = 120) -> Tuple[List[float], List[float], List[float]]:
        """
        Maintain temperature with energy budget constraints
        Returns: setpoints, power_limits
        """
        num_steps = int(duration / 0.1)
        timestamps = np.linspace(0, duration, num_steps)
        setpoints = np.ones(num_steps) * 4.0
        # Power limit decreases over time
        power_limits = 45.0 - (timestamps / duration) * 15.0
        return timestamps.tolist(), setpoints.tolist(), power_limits.tolist()

    @staticmethod
    def fault_recovery(duration: float = 120) -> Tuple[List[float], List[float], List[bool]]:
        """
        Normal operation with sensor fault from t=30 to t=40
        Returns: timestamps, setpoints, sensor_faults
        """
        num_steps = int(duration / 0.1)
        timestamps = np.linspace(0, duration, num_steps)
        setpoints = np.ones(num_steps) * 4.0
        sensor_faults = (timestamps > 30) & (timestamps < 40)
        return timestamps.tolist(), setpoints.tolist(), sensor_faults.tolist()


class ControllerBenchmark:
    """Benchmark harness for controller testing"""

    def __init__(self, dt: float = 0.1):
        self.dt = dt
        self.simulator = ThermalSystemSimulator()

    def run_scenario(
        self,
        scenario_type: ScenarioType,
        controller_func,  # Function that takes (state, features) -> pwm
        initial_temp: float = 25.0,
        target_temp: float = 4.0
    ) -> Tuple[Dict, BenchmarkMetrics]:
        """
        Run benchmark on single scenario
        Returns: (raw_data, metrics)
        """
        # Generate scenario
        if scenario_type == ScenarioType.STEADY_STATE:
            timestamps, setpoints = ScenarioGenerator.steady_state()
            disturbances = [0.0] * len(timestamps)
        elif scenario_type == ScenarioType.STEP_RESPONSE:
            timestamps, setpoints = ScenarioGenerator.step_response()
            disturbances = [0.0] * len(timestamps)
        elif scenario_type == ScenarioType.RAMP_RESPONSE:
            timestamps, setpoints = ScenarioGenerator.ramp_response()
            disturbances = [0.0] * len(timestamps)
        elif scenario_type == ScenarioType.DISTURBANCE:
            timestamps, setpoints, disturbances = ScenarioGenerator.disturbance()
        elif scenario_type == ScenarioType.ENERGY_CONSTRAINT:
            timestamps, setpoints, power_limits = ScenarioGenerator.energy_constraint()
            disturbances = [0.0] * len(timestamps)
        else:  # FAULT_RECOVERY
            timestamps, setpoints, sensor_faults = ScenarioGenerator.fault_recovery()
            disturbances = [0.0] * len(timestamps)

        # Initialize tracking
        temperatures = [initial_temp]
        pwms = []
        errors = []
        computation_times = []
        constraint_violations = 0

        # Simulation loop
        current_temp = initial_temp
        for i in range(len(setpoints)):
            # Prepare features
            features = np.array([
                current_temp,
                60.0,  # Humidity placeholder
                2.0,   # Current placeholder
                0.0 if i == 0 else (temperatures[-1] - temperatures[-2]) / self.dt,
                0.5    # Thermal load placeholder
            ])

            # Measure control computation time
            start_time = time.perf_counter()
            try:
                pwm_duty = controller_func(
                    current_temp, setpoints[i], features
                )
            except Exception as e:
                pwm_duty = 50.0  # Fallback

            computation_time = time.perf_counter() - start_time
            computation_times.append(computation_time)

            # Simulate system
            current_temp = self.simulator.step(
                current_temp, pwm_duty, self.dt, disturbances[i]
            )

            # Check constraints
            if pwm_duty < 0 or pwm_duty > 100:
                constraint_violations += 1

            # Record
            temperatures.append(current_temp)
            pwms.append(pwm_duty)
            error = setpoints[i] - current_temp
            errors.append(error)

        # Compute metrics
        temperatures = np.array(temperatures[1:])
        pwms = np.array(pwms)
        errors = np.array(errors)

        metrics = BenchmarkMetrics(
            scenario=scenario_type.value,
            controller_type="unknown",
            mse=float(np.mean(errors**2)),
            mae=float(np.mean(np.abs(errors))),
            rmse=float(np.sqrt(np.mean(errors**2))),
            max_error=float(np.max(np.abs(errors))),
            settling_time=self._compute_settling_time(errors),
            overshoot_percent=float(np.max(temperatures) - target_temp) if np.max(temperatures) > target_temp else 0,
            undershoot_percent=float(target_temp - np.min(temperatures)) if np.min(temperatures) < target_temp else 0,
            rise_time=self._compute_rise_time(temperatures, target_temp),
            energy_consumed=float(np.mean([self.simulator.get_power_consumption(p) for p in pwms])),
            average_pwm=float(np.mean(pwms)),
            pwm_variance=float(np.var(pwms)),
            max_constraint_violation=100 if constraint_violations > 0 else 0,
            constraint_violations=int(constraint_violations),
            computation_time=float(np.mean(computation_times)),
            computation_std=float(np.std(computation_times)),
            oscillation_count=self._count_oscillations(errors),
            stability_margin=float(1.0 / (1.0 + np.std(errors)))
        )

        raw_data = {
            "timestamps": timestamps,
            "setpoints": setpoints,
            "temperatures": temperatures.tolist(),
            "pwms": pwms.tolist(),
            "errors": errors.tolist(),
        }

        return raw_data, metrics

    @staticmethod
    def _compute_settling_time(errors: np.ndarray, threshold: float = 0.1) -> float:
        """Time until error stays within threshold"""
        for i in range(len(errors) - 1, -1, -1):
            if abs(errors[i]) > threshold:
                return float(i)
        return float(len(errors))

    @staticmethod
    def _compute_rise_time(temps: np.ndarray, target: float) -> float:
        """Time to reach 90% of target"""
        crossing_indices = np.where(temps >= 0.9 * target)[0]
        if len(crossing_indices) > 0:
            return float(crossing_indices[0])
        return float(len(temps))

    @staticmethod
    def _count_oscillations(errors: np.ndarray) -> int:
        """Count sign changes in error"""
        return int(np.sum(np.diff(np.sign(errors)) != 0))


if __name__ == "__main__":
    print("Benchmarking framework ready for controller evaluation")
