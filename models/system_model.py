"""
State-Space System Model for Cold Storage
Aligns with research proposal: Predictive Maintenance of Mobile Cold Storage Systems
Using Stochastic Recursive Gradient (SRG) and Non-Convex Optimization

State Vector: Xt = [T_core, H_core, L_thermal, D_health]^T
Measurement Vector (6 SENSORS): yt = [T_m, H, V, I_p, T_amb, D]^T
  - T_m: Internal temperature (Sensor 1: DHT22 or TMP36) [°C]
  - H: Internal humidity (Sensor 2: DHT22) [%]
  - V: Vibration magnitude (Sensor 3: MPU6050) [m/s²] - CRITICAL for mechanical degradation
  - I_p: Peltier current (Sensor 4: ACS712) [A]
  - T_amb: Ambient temperature (Sensor 5: TMP36) [°C]
  - D: Door status (Sensor 6: Digital switch) [0=closed, 1=open]
Control Input: uc ∈ [0,1] (PWM duty cycle)
"""

import numpy as np
from typing import Dict, Tuple, Optional
import logging

logger = logging.getLogger(__name__)


class ColdStorageStateModel:
    """
    Physics-based state evolution model for cold storage system

    State variables (hidden, not directly measured):
    - T_core: Internal cold box temperature [°C]
    - H_core: Internal moisture/humidity level [g/m³]
    - L_thermal: Thermal load (heat penetration rate) [W]
    - D_health: Degradation health index [0-1, where 1=new, 0.3=critical]
    """

    def __init__(self, config: Optional[Dict] = None):
        """Initialize state model with physics parameters"""

        self.config = config or {}

        # === THERMAL PARAMETERS ===
        self.R_thermal = 0.015  # Thermal resistance [°C/W]
        self.C_thermal = 1200.0  # Thermal capacitance [J/°C]
        self.tau_thermal = self.R_thermal * self.C_thermal  # Time constant ~18s

        # === PELTIER COOLING CHARACTERISTICS ===
        self.Q_max = 120.0      # Maximum cooling power [W] at uc=1.0
        self.COP = 0.6          # Coefficient of Performance (efficiency)
        self.I_max = 5.0        # Maximum current [A]
        self.V_nom = 12.0       # Nominal voltage [V]

        # === HUMIDITY DYNAMICS ===
        self.tau_humidity = 120.0  # Humidity response time [s]
        self.H_sat = 30.0       # Saturation humidity [g/m³]

        # === DEGRADATION PARAMETERS (From Research: α, β, γ, η, ζ) ===
        # These are learned by SRG optimizer online
        self.alpha = 0.00001      # Thermal stress coefficient (Sensor 1: T_m)
        self.beta = 0.0008        # Current stress coefficient (Sensor 4: I_p)
        self.gamma = 0.00012      # Thermal cycling stress coefficient (dT/dt)
        self.eta_ambient = 0.00004  # Ambient temperature stress coefficient (Sensor 5: T_amb)
        self.zeta = 0.0005        # Vibration/mechanical stress coefficient (Sensor 3: V) - NEW!

        # === SETPOINTS ===
        self.T_target = 4.0     # Target temperature [°C]

        logger.info("ColdStorageStateModel initialized")

    def state_evolution(self,
                       X: np.ndarray,      # Current state [T_core, H_core, L_thermal, D_health]
                       u_c: float,         # Control input: PWM [0-1]
                       T_amb: float,       # Ambient temperature [°C]
                       Q_load: float,      # Heat load from products [W]
                       dt: float = 0.1     # Time step [s]
                       ) -> Tuple[np.ndarray, Dict]:
        """
        State evolution: X(t+1) = f(X(t), u(t)) + ω(t)

        Physics equations:
        - Thermal: dT/dt = (1/τ_thermal) * (T_amb - T_core) + (Q_load - Q_cooling) / C_thermal
        - Humidity: dH/dt = (1/τ_H) * (H_sat - H_core) + leakage
        - Thermal load: dL/dt = -L/τ_load + disturbance
        - Degradation: dD/dt = α*t² + β*I² + γ*|dT/dt|² + η*T_deviation
        """

        T_core, H_core, L_thermal, D_health = X

        # Constraint PWM to [0, 1]
        u_c = np.clip(u_c, 0.0, 1.0)

        # === CALCULATE COOLING POWER ===
        Q_cooling = self.Q_max * u_c  # Cooling output [W]

        # === PELTIER CURRENT (affects degradation) ===
        # P = V*I, so I = P/V, with voltage drop consideration
        I_peltier = (Q_cooling / self.COP) / max(self.V_nom - 0.1*u_c, 0.1)
        I_peltier = np.clip(I_peltier, 0.0, self.I_max)

        # === THERMAL DYNAMICS ===
        # Natural heat leak + load heat - cooling
        Q_net = (T_amb - T_core) / self.R_thermal + Q_load - Q_cooling
        dT_dt = Q_net / self.C_thermal
        T_core_new = T_core + dT_dt * dt
        T_core_new = np.clip(T_core_new, -25.0, 50.0)

        # === HUMIDITY DYNAMICS ===
        # Humidity increase from infiltration, decrease from cooling
        H_leak = 0.002 * (T_amb - T_core)  # Infiltration [g/m³/s]
        H_removal = 0.03 * u_c  # Cooling removes moisture [g/m³/s]
        dH_dt = H_leak - H_removal
        H_core_new = H_core + dH_dt * dt
        H_core_new = np.clip(H_core_new, 0.0, self.H_sat)

        # === THERMAL LOAD DYNAMICS ===
        # Exponential decay of load with time constant
        tau_load = 300.0  # Load decay time constant [s]
        L_thermal_new = L_thermal * np.exp(-dt / tau_load)

        # === DEGRADATION DYNAMICS (Research Model) ===
        # D_health(t+1) = D_health(t) + α*t² + β*Vis + γ*Thermal_Dgs
        temp_deviation = abs(T_core - self.T_target)

        # Stress factors
        thermal_stress = self.alpha * (temp_deviation ** 2)  # Temperature deviation stress
        electrical_stress = self.beta * (I_peltier ** 2)     # Current stress
        cycling_stress = self.gamma * (dT_dt ** 2)           # Thermal cycling stress
        ambient_stress = self.eta_ambient * (T_amb ** 2)     # Ambient temperature stress

        # Total degradation rate [per second]
        degradation_rate = thermal_stress + electrical_stress + cycling_stress + ambient_stress

        D_health_new = D_health + degradation_rate * dt
        D_health_new = np.clip(D_health_new, 0.0, 1.0)

        # === ADD PROCESS NOISE ω(t) ===
        # Small stochastic perturbations
        noise_magnitude = 0.001
        omega = np.random.normal(0, noise_magnitude, 4)

        # New state vector
        X_new = np.array([
            T_core_new + omega[0],
            H_core_new + omega[1],
            L_thermal_new + omega[2],
            D_health_new + omega[3]
        ])

        # Return state and auxiliary variables for logging
        aux = {
            'T_core': float(T_core_new),
            'H_core': float(H_core_new),
            'L_thermal': float(L_thermal_new),
            'D_health': float(D_health_new),
            'Q_cooling': float(Q_cooling),
            'I_peltier': float(I_peltier),
            'dT_dt': float(dT_dt),
            'temp_deviation': float(temp_deviation),
            'thermal_stress': float(thermal_stress),
            'electrical_stress': float(electrical_stress),
            'cycling_stress': float(cycling_stress),
            'degradation_rate': float(degradation_rate)
        }

        return X_new, aux

    def measurement_model(self,
                         X: np.ndarray,      # State vector
                         T_amb: float,       # Ambient temperature
                         u_c: float          # Control input
                         ) -> Tuple[np.ndarray, Dict]:
        """
        Measurement model: y(t) = h(X(t)) + V(t)

        Measurement vector: yt = [T_m, T_amb, H, I_p, V_s, D]^T
        where:
        - T_m: Measured internal temperature (noisy T_core)
        - T_amb: Ambient temperature (measured directly)
        - H: Humidity (noisy H_core)
        - I_p: Peltier current (inferred from u_c)
        - V_s: Vibration sensor (proxy for degradation)
        - D: Door sensor state (0/1)
        """

        T_core, H_core, L_thermal, D_health = X

        # Calculate Peltier current
        Q_cooling = self.Q_max * np.clip(u_c, 0, 1)
        I_peltier = (Q_cooling / self.COP) / max(self.V_nom, 0.1)
        I_peltier = np.clip(I_peltier, 0.0, self.I_max)

        # === MEASUREMENT VECTOR ===
        # Add measurement noise V(t)
        noise_T = np.random.normal(0, 0.2)         # Temperature noise [°C]
        noise_H = np.random.normal(0, 0.5)         # Humidity noise [g/m³]
        noise_I = np.random.normal(0, 0.05)        # Current noise [A]
        noise_V = np.random.normal(0, 0.02)        # Vibration noise

        T_measured = T_core + noise_T
        H_measured = H_core + noise_H
        I_measured = I_peltier + noise_I

        # Vibration proxy: increases with degradation and current
        V_sensor = 0.5 * D_health + 0.3 * abs(I_measured / self.I_max) + noise_V
        V_sensor = np.clip(V_sensor, 0.0, 1.0)

        # Door sensor (binary): assume closed
        D_sensor = 0.0  # 0 = closed, 1 = open

        y_measured = np.array([
            T_measured,
            T_amb,
            H_measured,
            I_measured,
            V_sensor,
            D_sensor
        ])

        aux = {
            'T_measured': float(T_measured),
            'H_measured': float(H_measured),
            'I_measured': float(I_measured),
            'V_sensor': float(V_sensor),
            'D_sensor': float(D_sensor)
        }

        return y_measured, aux

    def update_degradation_params(self, alpha: float, beta: float, gamma: float, eta: float):
        """Update SRG-learned degradation parameters"""
        self.alpha = alpha
        self.beta = beta
        self.gamma = gamma
        self.eta_ambient = eta
        logger.info(f"Updated degradation params: α={alpha:.6f}, β={beta:.6f}, γ={gamma:.6f}, η={eta:.6f}")

    def get_state_names(self) -> list:
        """Get state variable names"""
        return ['T_core [°C]', 'H_core [g/m³]', 'L_thermal [W]', 'D_health [0-1]']

    def get_measurement_names(self) -> list:
        """Get measurement variable names"""
        return ['T_m [°C]', 'T_amb [°C]', 'H [g/m³]', 'I_p [A]', 'V_s [0-1]', 'D [0-1]']
