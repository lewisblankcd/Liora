"""
Baseline Control Strategies for Comparison
Implements Reactive PID and SRG-only controllers for benchmarking
"""

import numpy as np
from typing import Tuple, Dict, List
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class ControlOutput:
    """Standard control output structure"""
    pwm_duty: float  # 0-100%
    timestamp: datetime
    error: float
    derivative: float
    integral: float
    strategy: str


class ReactivePIDController:
    """
    Baseline: Traditional Reactive PID Control
    No optimization, purely error-driven feedback
    """

    def __init__(self, kp: float = 0.5, ki: float = 0.1, kd: float = 0.2):
        self.kp = kp
        self.ki = ki
        self.kd = kd

        self.integral = 0.0
        self.previous_error = 0.0
        self.integral_limit = 10.0

    def compute_control(
        self,
        current_temp: float,
        target_temp: float,
        dt: float = 0.1
    ) -> ControlOutput:
        """
        Standard PID control law
        u(t) = Kp*e(t) + Ki*∫e(t)dt + Kd*de(t)/dt
        """
        error = target_temp - current_temp

        # Proportional term
        p_term = self.kp * error

        # Integral term with anti-windup
        self.integral += error * dt
        self.integral = np.clip(self.integral, -self.integral_limit, self.integral_limit)
        i_term = self.ki * self.integral

        # Derivative term
        derivative = (error - self.previous_error) / dt if dt > 0 else 0
        d_term = self.kd * derivative

        # Total control signal
        control_signal = p_term + i_term + d_term
        pwm_duty = np.clip(control_signal, 0, 100)

        self.previous_error = error

        return ControlOutput(
            pwm_duty=pwm_duty,
            timestamp=datetime.now(),
            error=error,
            derivative=derivative,
            integral=self.integral,
            strategy="ReactivePI D"
        )

    def reset(self):
        """Reset controller state"""
        self.integral = 0.0
        self.previous_error = 0.0


class SRGOnlyController:
    """
    Baseline: SRG Optimization Without Non-Convex Hybridization
    Tests SRG performance in isolation
    """

    def __init__(
        self,
        learning_rate: float = 0.001,
        momentum: float = 0.9,
        variance_reduction: float = 0.01
    ):
        self.learning_rate = learning_rate
        self.momentum = momentum
        self.variance_reduction = variance_reduction

        self.velocity = np.zeros(3)  # [heating, cooling, standby]
        self.accumulated_gradient = 0.0
        self.gradient_history: List[float] = []

    def compute_control(
        self,
        features: np.ndarray,
        target_temp: float,
        current_temp: float
    ) -> ControlOutput:
        """
        SRG-only control without global optimization
        Gradient descent on thermal model
        """
        # Feature vector: [T, H, I, dT/dt, thermal_load, ...]
        error = target_temp - current_temp

        # Approximate gradient of cost function J = 0.5 * error^2
        gradient = -error * features[3] if len(features) > 3 else -error

        # Variance reduction with exponential moving average
        self.accumulated_gradient = (
            (1 - self.variance_reduction) * self.accumulated_gradient +
            self.variance_reduction * gradient
        )

        # Momentum-based update
        self.velocity = (
            self.momentum * self.velocity +
            self.learning_rate * self.accumulated_gradient
        )

        # Convert velocity to PWM duty
        pwm_duty = 50 + np.clip(self.velocity, -50, 50)

        self.gradient_history.append(gradient)

        return ControlOutput(
            pwm_duty=float(pwm_duty),
            timestamp=datetime.now(),
            error=error,
            derivative=gradient,
            integral=self.accumulated_gradient,
            strategy="SRG-Only"
        )

    def reset(self):
        """Reset controller state"""
        self.velocity = np.zeros(3)
        self.accumulated_gradient = 0.0
        self.gradient_history.clear()


class OnOffController:
    """
    Baseline: Simple On-Off (Bang-Bang) Control
    Minimal sophistication reference point
    """

    def __init__(self, hysteresis: float = 0.5):
        self.hysteresis = hysteresis
        self.state = False  # False=off, True=on

    def compute_control(
        self,
        current_temp: float,
        target_temp: float
    ) -> ControlOutput:
        """
        Simple hysteresis-based on-off control
        """
        upper_bound = target_temp + self.hysteresis
        lower_bound = target_temp - self.hysteresis

        if current_temp > upper_bound:
            self.state = False
        elif current_temp < lower_bound:
            self.state = True

        pwm_duty = 100.0 if self.state else 0.0
        error = target_temp - current_temp

        return ControlOutput(
            pwm_duty=pwm_duty,
            timestamp=datetime.now(),
            error=error,
            derivative=0.0,
            integral=float(self.state),
            strategy="OnOff"
        )


class FixedSetpointController:
    """
    Baseline: Open-loop Fixed Setpoint
    No feedback - worst case scenario
    """

    def __init__(self, fixed_pwm: float = 50.0):
        self.fixed_pwm = np.clip(fixed_pwm, 0, 100)

    def compute_control(
        self,
        current_temp: float = None,
        target_temp: float = None
    ) -> ControlOutput:
        """
        Constant PWM duty cycle - no adaptation
        """
        return ControlOutput(
            pwm_duty=self.fixed_pwm,
            timestamp=datetime.now(),
            error=0.0,
            derivative=0.0,
            integral=0.0,
            strategy="FixedSetpoint"
        )


@dataclass
class BaselineComparison:
    """Results container for baseline comparisons"""
    pid_performance: Dict = field(default_factory=dict)
    srg_only_performance: Dict = field(default_factory=dict)
    onoff_performance: Dict = field(default_factory=dict)
    fixed_performance: Dict = field(default_factory=dict)

    def summary(self) -> str:
        """Generate summary comparison"""
        lines = [
            "=== Baseline Control Comparison ===",
            f"PID:        {self.pid_performance}",
            f"SRG-Only:   {self.srg_only_performance}",
            f"On-Off:     {self.onoff_performance}",
            f"Fixed:      {self.fixed_performance}",
        ]
        return "\n".join(lines)


class BaselineSimulator:
    """Runs baseline controllers on test scenarios"""

    def __init__(self, dt: float = 0.1):
        self.dt = dt
        self.pid_controller = ReactivePIDController()
        self.srg_controller = SRGOnlyController()
        self.onoff_controller = OnOffController()
        self.fixed_controller = FixedSetpointController(pwm=50)

    def simulate_temperature_response(
        self,
        duration: float = 100,
        target_temp: float = 4.0,
        initial_temp: float = 25.0,
        tau: float = 5.0  # Time constant
    ) -> Dict:
        """
        Simulate all baseline controllers on same thermal system
        tau: thermal system time constant (seconds)
        """
        num_steps = int(duration / self.dt)

        results = {
            "pid": {"temps": [], "pwms": [], "errors": []},
            "srg": {"temps": [], "pwms": [], "errors": []},
            "onoff": {"temps": [], "pwms": [], "errors": []},
            "fixed": {"temps": [], "pwms": [], "errors": []},
        }

        # Initial conditions
        temps = {
            "pid": initial_temp,
            "srg": initial_temp,
            "onoff": initial_temp,
            "fixed": initial_temp,
        }

        features = np.array([initial_temp, 60.0, 2.0, 0.0, 0.5])

        for step in range(num_steps):
            for controller_name in ["pid", "srg", "onoff", "fixed"]:
                # Get control output
                if controller_name == "pid":
                    control = self.pid_controller.compute_control(
                        temps[controller_name], target_temp, self.dt
                    )
                elif controller_name == "srg":
                    control = self.srg_controller.compute_control(
                        features, target_temp, temps[controller_name]
                    )
                elif controller_name == "onoff":
                    control = self.onoff_controller.compute_control(
                        temps[controller_name], target_temp
                    )
                else:  # fixed
                    control = self.fixed_controller.compute_control()

                # Simulate thermal dynamics: dT/dt = -1/tau * (T - T_ambient) + k*PWM
                cooling_effect = -(temps[controller_name] - target_temp) / tau
                pwm_effect = 0.01 * control.pwm_duty  # Scale PWM effect
                temp_change = cooling_effect + pwm_effect

                temps[controller_name] += temp_change * self.dt

                # Record results
                results[controller_name]["temps"].append(temps[controller_name])
                results[controller_name]["pwms"].append(control.pwm_duty)
                results[controller_name]["errors"].append(control.error)

        return results

    def compute_metrics(self, simulation_results: Dict) -> BaselineComparison:
        """Compute performance metrics for all baselines"""
        comparison = BaselineComparison()

        for controller, data in simulation_results.items():
            metrics = {
                "mse": float(np.mean(np.array(data["errors"])**2)),
                "mae": float(np.mean(np.abs(data["errors"]))),
                "max_error": float(np.max(np.abs(data["errors"]))),
                "overshoot": float(np.max(data["temps"]) - 4.0) if np.max(data["temps"]) > 4.0 else 0,
                "settling_time": self._compute_settling_time(data["errors"]),
                "control_effort": float(np.mean(np.abs(np.diff(data["pwms"])))),
            }

            if controller == "pid":
                comparison.pid_performance = metrics
            elif controller == "srg":
                comparison.srg_only_performance = metrics
            elif controller == "onoff":
                comparison.onoff_performance = metrics
            else:
                comparison.fixed_performance = metrics

        return comparison

    @staticmethod
    def _compute_settling_time(errors: List[float], threshold: float = 0.1) -> float:
        """Compute settling time (time to stay within threshold)"""
        for i, error in enumerate(reversed(errors)):
            if abs(error) > threshold:
                return len(errors) - i
        return len(errors)


if __name__ == "__main__":
    # Example baseline comparison
    simulator = BaselineSimulator(dt=0.1)
    results = simulator.simulate_temperature_response(duration=100)
    comparison = simulator.compute_metrics(results)
    print(comparison.summary())
