"""
LIORA Hardware Configuration
Customize this file with your actual Raspberry Pi pin assignments and sensor addresses
"""

from dataclasses import dataclass
from typing import Optional


@dataclass
class GPIOConfig:
    """GPIO Pin Configuration"""
    # Peltier Module PWM Control
    PELTIER_PWM_PIN: int = 18  # GPIO18 - PWM output (BCM numbering)
    PELTIER_PWM_FREQUENCY: int = 1000  # 1 kHz

    # Enable/Disable Pins (optional)
    PELTIER_ENABLE_PIN: Optional[int] = 17  # GPIO17
    PELTIER_DIRECTION_PIN: Optional[int] = 27  # GPIO27 for heating/cooling direction

    # SENSOR 3: Vibration Sensor (V) - MPU6050 I2C (mechanical degradation detection)
    # Vibration sensor is on I2C bus, see I2CConfig.MPU6050_ADDR

    # SENSOR 6: Door Sensor (D) - Binary input
    DOOR_SENSOR_PIN: int = 26  # GPIO26 - Door open/closed (LOW=closed, HIGH=open)

    # Status LEDs
    STATUS_LED_GREEN: Optional[int] = 22  # Green = OK
    STATUS_LED_YELLOW: Optional[int] = 23  # Yellow = Warning
    STATUS_LED_RED: Optional[int] = 24  # Red = Error

    # Button/Emergency Stop
    EMERGENCY_STOP_PIN: Optional[int] = 25
    RESET_BUTTON_PIN: Optional[int] = 26


@dataclass
class I2CConfig:
    """I2C Bus Configuration"""
    BUS_NUMBER: int = 1  # I2C-1 on Pi (default)

    # DHT22 Temperature/Humidity (I2C address if using I2C version)
    DHT22_ADDR: Optional[int] = 0x77  # If I2C, otherwise use GPIO
    DHT22_GPIO_PIN: int = 4  # GPIO4 if using digital DHT22

    # ADS1115 ADC (for analog sensors: TMP36, ACS712)
    ADS1115_ADDR: int = 0x48  # Default ADS1115 address
    ADS1115_CHANNEL_TEMP_AMBIENT: int = 0  # Channel A0 for TMP36
    ADS1115_CHANNEL_CURRENT: int = 1  # Channel A1 for ACS712
    ADS1115_CHANNEL_VOLTAGE: int = 2  # Channel A2 for voltage divider

    # Optional: Second ADS1115 for expansion
    ADS1115_ADDR_2: Optional[int] = 0x49

    # SENSOR 3: MPU6050 Vibration/Accelerometer (I2C) - For mechanical degradation detection
    MPU6050_ADDR: int = 0x68  # MPU6050 default I2C address (can be 0x69 if AD0 pin HIGH)
    MPU6050_BUS: int = 1  # Same I2C bus as other sensors


@dataclass
class SensorCalibration:
    """Sensor Calibration Constants"""
    # TMP36 Calibration (10mV per degree C, 500mV at 0C)
    TMP36_V_AT_0C: float = 0.5  # Volts
    TMP36_MV_PER_C: float = 0.01  # Volts per Celsius

    # ACS712 Current Sensor (30A version: 66mV per A, 2.5V at 0A)
    ACS712_V_AT_0A: float = 2.5  # Volts
    ACS712_MV_PER_A: float = 0.066  # Volts per Ampere

    # ADC Configuration
    ADC_REFERENCE_VOLTAGE: float = 3.3  # Volts (Pi GPIO reference)
    ADC_BITS: int = 16  # ADS1115 is 16-bit

    # Offset corrections
    TEMP_OFFSET_C: float = 0.0  # Calibration offset
    CURRENT_OFFSET_A: float = 0.0  # Calibration offset


@dataclass
class ControlLimits:
    """Temperature and Power Control Limits"""
    # Temperature Control
    TARGET_TEMP_C: float = 4.0  # Target setpoint
    TEMP_MIN_C: float = 0.0  # Minimum safe temperature
    TEMP_MAX_C: float = 8.0  # Maximum safe temperature
    TEMP_HYSTERESIS_C: float = 0.5  # Hysteresis band

    # Power Limits
    MAX_CURRENT_A: float = 5.0  # Maximum Peltier current
    MAX_VOLTAGE_V: float = 12.0  # Maximum supply voltage
    MAX_POWER_W: float = 60.0  # Maximum power consumption

    # Rate Limits
    TEMP_RATE_LIMIT_C_PER_MIN: float = 2.0  # Max cooling rate
    PWM_CHANGE_RATE_PERCENT_PER_SEC: float = 10.0  # Max PWM change rate


@dataclass
class SensorSamplingConfig:
    """Sensor Sampling Configuration"""
    # Sampling Rates
    TEMPERATURE_SAMPLE_RATE_HZ: float = 10.0  # 10 Hz
    HUMIDITY_SAMPLE_RATE_HZ: float = 5.0  # 5 Hz
    CURRENT_SAMPLE_RATE_HZ: float = 20.0  # 20 Hz (Nyquist > switching freq)
    VOLTAGE_SAMPLE_RATE_HZ: float = 5.0  # 5 Hz

    # Filtering
    EMA_ALPHA: float = 0.3  # Exponential moving average smoothing
    MEDIAN_FILTER_SIZE: int = 5  # Median filter window

    # Buffer Sizes
    SENSOR_BUFFER_SIZE: int = 1000
    FEATURE_BUFFER_SIZE: int = 100


@dataclass
class OptimizationConfig:
    """SRG and Non-Convex Optimizer Configuration"""
    # SRG Parameters
    SRG_LEARNING_RATE: float = 0.001
    SRG_MOMENTUM: float = 0.9
    SRG_VARIANCE_REDUCTION: bool = True
    SRG_MAX_ITERATIONS: int = 100

    # Non-Convex Optimizer
    NONCONVEX_POPULATION_SIZE: int = 20
    NONCONVEX_GENERATIONS: int = 100
    NONCONVEX_MUTATION_RATE: float = 0.1
    NONCONVEX_CROSSOVER_RATE: float = 0.8
    NONCONVEX_INITIAL_TEMP: float = 1.0  # Simulated annealing

    # Hybrid Strategy
    SRG_WEIGHT: float = 0.7  # 70% SRG, 30% non-convex
    UPDATE_FREQUENCY_HZ: float = 10.0  # Control update rate


@dataclass
class RULConfig:
    """Remaining Useful Life Prediction Configuration"""
    # Degradation Model
    NOMINAL_LIFESPAN_HOURS: float = 8760.0  # 1 year of continuous operation
    HEALTH_THRESHOLD_WARNING: float = 0.6  # 60% health = warning
    HEALTH_THRESHOLD_CRITICAL: float = 0.3  # 30% health = critical

    # Degradation Factors
    TEMPERATURE_STRESS_FACTOR: float = 0.8  # Higher = faster degradation with temp
    CURRENT_STRESS_FACTOR: float = 0.6  # Stress from high current
    CYCLING_STRESS_FACTOR: float = 0.4  # Thermal cycling damage

    # Monitoring
    PREDICT_EVERY_N_SAMPLES: int = 100  # Run RUL prediction every N samples
    HISTORY_WINDOW_HOURS: float = 24.0  # Use 24-hour history


@dataclass
class LoggingConfig:
    """Logging Configuration"""
    LOG_LEVEL: str = "INFO"  # DEBUG, INFO, WARNING, ERROR
    LOG_DIR: str = "logs"

    SENSOR_LOG_FILE: str = "logs/sensor_logs/sensors.log"
    CONTROL_LOG_FILE: str = "logs/control_logs/control.log"
    PREDICTION_LOG_FILE: str = "logs/prediction_logs/predictions.log"

    MAX_LOG_SIZE_MB: int = 100
    BACKUP_COUNT: int = 10


@dataclass
class APIConfig:
    """Dashboard API Configuration"""
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    DEBUG: bool = True

    # CORS
    ALLOW_ORIGINS: list = None
    ALLOW_CREDENTIALS: bool = True
    ALLOW_METHODS: list = None
    ALLOW_HEADERS: list = None

    # WebSocket
    WS_HEARTBEAT_INTERVAL_SEC: float = 5.0
    WS_MAX_CONNECTIONS: int = 10

    # Rate Limiting
    REQUESTS_PER_MINUTE: int = 1000


class HardwareManager:
    """Unified Hardware Configuration Manager"""

    def __init__(self):
        self.gpio = GPIOConfig()
        self.i2c = I2CConfig()
        self.calibration = SensorCalibration()
        self.control_limits = ControlLimits()
        self.sampling = SensorSamplingConfig()
        self.optimization = OptimizationConfig()
        self.rul = RULConfig()
        self.logging = LoggingConfig()
        self.api = APIConfig()

    def validate_config(self) -> bool:
        """Validate hardware configuration for safety"""
        errors = []

        # Temperature limits
        if self.control_limits.TEMP_MIN_C >= self.control_limits.TEMP_MAX_C:
            errors.append("TEMP_MIN_C must be less than TEMP_MAX_C")

        if not (self.control_limits.TEMP_MIN_C <= self.control_limits.TARGET_TEMP_C <= self.control_limits.TEMP_MAX_C):
            errors.append("TARGET_TEMP_C must be within TEMP_MIN_C and TEMP_MAX_C")

        # Power limits
        if self.control_limits.MAX_CURRENT_A <= 0:
            errors.append("MAX_CURRENT_A must be positive")

        # Sampling
        if self.sampling.EMA_ALPHA < 0 or self.sampling.EMA_ALPHA > 1:
            errors.append("EMA_ALPHA must be between 0 and 1")

        # Health thresholds
        if self.rul.HEALTH_THRESHOLD_CRITICAL >= self.rul.HEALTH_THRESHOLD_WARNING:
            errors.append("HEALTH_THRESHOLD_CRITICAL must be less than HEALTH_THRESHOLD_WARNING")

        if errors:
            print("⚠️  Configuration Errors:")
            for error in errors:
                print(f"  - {error}")
            return False

        return True

    def print_summary(self):
        """Print configuration summary"""
        print("\n" + "="*60)
        print("LIORA Hardware Configuration Summary")
        print("="*60)
        print(f"GPIO PWM Pin: GPIO{self.gpio.PELTIER_PWM_PIN}")
        print(f"I2C Bus: {self.i2c.BUS_NUMBER}")
        print(f"ADS1115 Address: 0x{self.i2c.ADS1115_ADDR:02X}")
        print(f"Target Temperature: {self.control_limits.TARGET_TEMP_C}°C")
        print(f"Control Range: {self.control_limits.TEMP_MIN_C}°C - {self.control_limits.TEMP_MAX_C}°C")
        print(f"Max Power: {self.control_limits.MAX_POWER_W}W")
        print(f"Sampling Rate: {self.sampling.TEMPERATURE_SAMPLE_RATE_HZ} Hz")
        print(f"SRG Learning Rate: {self.optimization.SRG_LEARNING_RATE}")
        print(f"Nominal Lifespan: {self.rul.NOMINAL_LIFESPAN_HOURS} hours")
        print("="*60 + "\n")


# Global configuration instance
config = HardwareManager()

if __name__ == "__main__":
    config.print_summary()
    if config.validate_config():
        print("✓ Configuration is valid!")
    else:
        print("✗ Configuration has errors!")
