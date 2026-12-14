"""
Ambient Temperature Sensor Driver
Reads external environment temperature for system compensation
"""

import time
import numpy as np
from typing import Optional, Tuple
from dataclasses import dataclass
from abc import ABC, abstractmethod
import json
from datetime import datetime


@dataclass
class AmbientTemperatureReading:
    """Single ambient temperature measurement"""
    temperature: float  # °C
    timestamp: float    # Unix timestamp
    raw_adc: int       # Raw ADC value
    quality_flag: bool # Data validity flag
    sensor_id: str     # Which sensor (external/internal)


class AmbientTemperatureSensor(ABC):
    """Abstract base for ambient temperature sensors"""

    @abstractmethod
    def read_temperature(self) -> AmbientTemperatureReading:
        """Read ambient temperature"""
        pass

    @abstractmethod
    def calibrate(self, reference_temp: float):
        """Calibrate sensor with known reference"""
        pass


class TMP36Sensor(AmbientTemperatureSensor):
    """
    TMP36 Analog Temperature Sensor
    Output: 10mV/°C offset by 500mV
    Range: -40 to +125°C
    """

    def __init__(
        self,
        adc_pin: int,
        vref: float = 3.3,
        resolution: int = 4096,
        sensor_id: str = "TMP36_EXT"
    ):
        self.adc_pin = adc_pin
        self.vref = vref  # Reference voltage (V)
        self.resolution = resolution  # ADC resolution
        self.sensor_id = sensor_id

        # Calibration parameters
        self.offset_voltage = 0.5  # V at 0°C
        self.scale_factor = 0.01  # V/°C (10mV/°C)
        self.calibration_offset = 0.0  # °C

        self.last_valid_reading: Optional[float] = None
        self.read_count = 0
        self.error_count = 0

    def read_temperature(self) -> AmbientTemperatureReading:
        """
        Read temperature from ADC
        T(°C) = (V_out - 0.5V) / 0.01V
        """
        try:
            # Simulate ADC read (would use real GPIO in production)
            raw_adc = self._read_adc()

            # Convert ADC to voltage
            voltage = (raw_adc / self.resolution) * self.vref

            # Convert voltage to temperature
            temperature = (voltage - self.offset_voltage) / self.scale_factor

            # Apply calibration offset
            temperature += self.calibration_offset

            # Validity checks
            quality_flag = self._validate_reading(temperature, voltage)

            if quality_flag:
                self.last_valid_reading = temperature

            self.read_count += 1

            return AmbientTemperatureReading(
                temperature=temperature,
                timestamp=time.time(),
                raw_adc=raw_adc,
                quality_flag=quality_flag,
                sensor_id=self.sensor_id
            )

        except Exception as e:
            self.error_count += 1
            # Return last valid reading if available
            if self.last_valid_reading is not None:
                return AmbientTemperatureReading(
                    temperature=self.last_valid_reading,
                    timestamp=time.time(),
                    raw_adc=0,
                    quality_flag=False,
                    sensor_id=self.sensor_id
                )
            raise

    def _read_adc(self) -> int:
        """
        Read ADC value
        In real implementation, would use GPIO/ADC library
        """
        try:
            # Simulated reading with noise
            nominal_voltage = 0.5 + 22.0 * self.scale_factor  # ~0.72V for 22°C
            nominal_adc = (nominal_voltage / self.vref) * self.resolution

            # Add small noise
            noise = np.random.normal(0, 10)
            return int(np.clip(nominal_adc + noise, 0, self.resolution - 1))
        except:
            return 0

    def _validate_reading(self, temperature: float, voltage: float) -> bool:
        """Validate reading is physically plausible"""
        # Check temperature range
        if temperature < -50 or temperature > 60:
            return False

        # Check voltage range
        if voltage < 0 or voltage > self.vref:
            return False

        # Check for stuck sensor
        if self.last_valid_reading is not None:
            temp_delta = abs(temperature - self.last_valid_reading)
            if temp_delta > 5.0:  # Unrealistic jump
                return False

        return True

    def calibrate(self, reference_temp: float):
        """Calibrate offset using known reference temperature"""
        reading = self.read_temperature()
        error = reference_temp - reading.temperature
        self.calibration_offset = error

    def get_diagnostics(self) -> dict:
        """Return sensor diagnostics"""
        if self.read_count == 0:
            error_rate = 0
        else:
            error_rate = self.error_count / self.read_count

        return {
            "sensor_id": self.sensor_id,
            "total_reads": self.read_count,
            "error_count": self.error_count,
            "error_rate": error_rate,
            "calibration_offset": self.calibration_offset,
            "last_valid_reading": self.last_valid_reading,
        }


class DHT22AmbientSensor(AmbientTemperatureSensor):
    """
    DHT22 with external temperature measurement
    Can be placed outside storage unit for environmental compensation
    """

    def __init__(self, gpio_pin: int, sensor_id: str = "DHT22_AMB"):
        self.gpio_pin = gpio_pin
        self.sensor_id = sensor_id

        self.last_temperature: Optional[float] = None
        self.last_humidity: Optional[float] = None
        self.last_read_time: Optional[float] = None
        self.read_interval = 2.0  # Min 2 seconds between reads

        self.read_count = 0
        self.error_count = 0

    def read_temperature(self) -> AmbientTemperatureReading:
        """
        Read ambient temperature from DHT22
        Note: Returns temperature component only
        """
        try:
            # Check read interval
            current_time = time.time()
            if (self.last_read_time is not None and
                current_time - self.last_read_time < self.read_interval):

                # Return cached reading
                return AmbientTemperatureReading(
                    temperature=self.last_temperature or 0,
                    timestamp=current_time,
                    raw_adc=0,
                    quality_flag=self.last_temperature is not None,
                    sensor_id=self.sensor_id
                )

            # Simulate DHT22 read
            temperature = self._read_dht22_temperature()
            raw_adc = 0

            quality_flag = self._validate_reading(temperature)

            if quality_flag:
                self.last_temperature = temperature
                self.last_read_time = current_time

            self.read_count += 1

            return AmbientTemperatureReading(
                temperature=temperature,
                timestamp=current_time,
                raw_adc=raw_adc,
                quality_flag=quality_flag,
                sensor_id=self.sensor_id
            )

        except Exception as e:
            self.error_count += 1
            if self.last_temperature is not None:
                return AmbientTemperatureReading(
                    temperature=self.last_temperature,
                    timestamp=time.time(),
                    raw_adc=0,
                    quality_flag=False,
                    sensor_id=self.sensor_id
                )
            raise

    def _read_dht22_temperature(self) -> float:
        """Simulate DHT22 temperature measurement"""
        # In real implementation, would use Adafruit_DHT library
        base_temp = 22.0 + 3.0 * np.sin(time.time() / 3600)  # Daily variation
        noise = np.random.normal(0, 0.5)
        return base_temp + noise

    def _validate_reading(self, temperature: float) -> bool:
        """Validate temperature reading"""
        if temperature < -40 or temperature > 80:
            return False

        if self.last_temperature is not None:
            if abs(temperature - self.last_temperature) > 3.0:
                return False

        return True

    def calibrate(self, reference_temp: float):
        """DHT22 already factory calibrated"""
        pass

    def get_diagnostics(self) -> dict:
        """Return diagnostics"""
        if self.read_count == 0:
            error_rate = 0
        else:
            error_rate = self.error_count / self.read_count

        return {
            "sensor_id": self.sensor_id,
            "total_reads": self.read_count,
            "error_count": self.error_count,
            "error_rate": error_rate,
            "last_temperature": self.last_temperature,
        }


class AmbientTemperatureCompensator:
    """
    Compensates internal temperature readings using ambient temperature
    Useful for controlling thermal gradients
    """

    def __init__(self, internal_sensor, ambient_sensor):
        self.internal_sensor = internal_sensor
        self.ambient_sensor = ambient_sensor

        self.compensation_factor = 0.1  # How much to weight ambient
        self.thermal_gradient_history = []

    def get_compensated_temperature(self) -> Tuple[float, float, float]:
        """
        Get temperature with ambient compensation
        Returns: (internal_temp, ambient_temp, gradient)
        """
        internal_reading = self.internal_sensor.read_temperature()
        ambient_reading = self.ambient_sensor.read_temperature()

        internal_temp = internal_reading.temperature
        ambient_temp = ambient_reading.temperature
        thermal_gradient = internal_temp - ambient_temp

        self.thermal_gradient_history.append(thermal_gradient)

        # Compensated reading
        compensated = internal_temp - self.compensation_factor * thermal_gradient

        return internal_temp, ambient_temp, thermal_gradient

    def get_gradient_statistics(self) -> dict:
        """Compute gradient statistics"""
        if not self.thermal_gradient_history:
            return {
                "mean_gradient": 0,
                "std_gradient": 0,
                "max_gradient": 0,
                "min_gradient": 0,
            }

        gradients = np.array(self.thermal_gradient_history[-100:])  # Last 100 readings

        return {
            "mean_gradient": float(np.mean(gradients)),
            "std_gradient": float(np.std(gradients)),
            "max_gradient": float(np.max(gradients)),
            "min_gradient": float(np.min(gradients)),
        }


class AmbientTemperatureLogger:
    """Logs ambient temperature for analysis"""

    def __init__(self, log_file: str = "logs/sensor_logs/ambient_temp.json"):
        self.log_file = log_file
        self.readings: list = []

    def log_reading(self, reading: AmbientTemperatureReading):
        """Log a reading"""
        entry = {
            "timestamp": reading.timestamp,
            "temperature": reading.temperature,
            "raw_adc": reading.raw_adc,
            "quality": reading.quality_flag,
            "sensor_id": reading.sensor_id,
            "datetime": datetime.fromtimestamp(reading.timestamp).isoformat()
        }
        self.readings.append(entry)

    def save(self):
        """Save logs to file"""
        try:
            with open(self.log_file, 'w') as f:
                json.dump(self.readings, f, indent=2)
        except Exception as e:
            print(f"Error saving ambient temperature logs: {e}")

    def get_statistics(self) -> dict:
        """Get statistics from logged readings"""
        if not self.readings:
            return {}

        temps = [r["temperature"] for r in self.readings if r["quality"]]

        if not temps:
            return {}

        return {
            "count": len(temps),
            "mean": float(np.mean(temps)),
            "std": float(np.std(temps)),
            "min": float(np.min(temps)),
            "max": float(np.max(temps)),
        }


if __name__ == "__main__":
    # Test ambient temperature sensors
    tmp36 = TMP36Sensor(adc_pin=0)
    dht22 = DHT22AmbientSensor(gpio_pin=4)

    # Read from both sensors
    for i in range(5):
        tmp_reading = tmp36.read_temperature()
        dht_reading = dht22.read_temperature()

        print(f"TMP36: {tmp_reading.temperature:.2f}°C (quality: {tmp_reading.quality_flag})")
        print(f"DHT22: {dht_reading.temperature:.2f}°C (quality: {dht_reading.quality_flag})")
        print()

        time.sleep(0.5)

    print("TMP36 Diagnostics:", tmp36.get_diagnostics())
    print("DHT22 Diagnostics:", dht22.get_diagnostics())
