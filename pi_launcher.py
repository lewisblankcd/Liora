
import asyncio
import logging
import signal
import sys
from typing import Optional
from pathlib import Path

try:
    import RPi.GPIO as GPIO
except ImportError:
    GPIO = None
    print("⚠️  RPi.GPIO not available - running in simulation mode")

from hardware_config import config
from data_sources.edge.sensor_manager import SensorManager
from models.hybrid_optimizer.hybrid_controller import HybridController
from control.peltier_controller import PeltierController
from control.power_manager import PowerManager
from control.constraints import ControlConstraints
from models.rul_predictor import RULPredictor
from evaluation.metrics import PerformanceMetrics
from dashboard.api.main import app as fastapi_app



class PiSystemManager:
    """Manages Raspberry Pi hardware initialization and lifecycle"""

    def __init__(self):
        self.logger = self._setup_logging()
        self.running = False
        self.cleanup_handlers = []

    def _setup_logging(self) -> logging.Logger:
        """Configure logging for Pi system"""
        log_dir = Path(config.logging.LOG_DIR) / "system"
        log_dir.mkdir(parents=True, exist_ok=True)

        logger = logging.getLogger("liora.pi")
        logger.setLevel(getattr(logging, config.logging.LOG_LEVEL))

        handler = logging.FileHandler(log_dir / "system.log")
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)

        return logger

    def initialize_gpio(self) -> bool:
        """Initialize GPIO for Peltier control"""
        if GPIO is None:
            self.logger.warning("GPIO not available - simulation mode")
            return False

        try:
            GPIO.setmode(GPIO.BCM)
            GPIO.setwarnings(False)

            # Setup PWM pin
            GPIO.setup(config.gpio.PELTIER_PWM_PIN, GPIO.OUT)

            # Setup optional pins
            if config.gpio.PELTIER_ENABLE_PIN:
                GPIO.setup(config.gpio.PELTIER_ENABLE_PIN, GPIO.OUT)

            if config.gpio.PELTIER_DIRECTION_PIN:
                GPIO.setup(config.gpio.PELTIER_DIRECTION_PIN, GPIO.OUT)

            # Setup status LEDs if configured
            for led_pin in [config.gpio.STATUS_LED_GREEN,
                           config.gpio.STATUS_LED_YELLOW,
                           config.gpio.STATUS_LED_RED]:
                if led_pin:
                    GPIO.setup(led_pin, GPIO.OUT)
                    GPIO.output(led_pin, GPIO.LOW)

            self.logger.info("GPIO initialized successfully")
            self.cleanup_handlers.append(self._cleanup_gpio)
            return True

        except Exception as e:
            self.logger.error(f"GPIO initialization failed: {e}")
            return False

    def _cleanup_gpio(self):
        """Cleanup GPIO on shutdown"""
        if GPIO is None:
            return
        try:
            GPIO.cleanup()
            self.logger.info("GPIO cleaned up")
        except Exception as e:
            self.logger.error(f"GPIO cleanup error: {e}")

    def set_status_led(self, status: str):
        """Set status LED (green/yellow/red)"""
        if GPIO is None:
            return

        try:
            # Turn off all LEDs first
            for led in [config.gpio.STATUS_LED_GREEN,
                       config.gpio.STATUS_LED_YELLOW,
                       config.gpio.STATUS_LED_RED]:
                if led:
                    GPIO.output(led, GPIO.LOW)

            # Turn on selected LED
            if status == "ok" and config.gpio.STATUS_LED_GREEN:
                GPIO.output(config.gpio.STATUS_LED_GREEN, GPIO.HIGH)
            elif status == "warning" and config.gpio.STATUS_LED_YELLOW:
                GPIO.output(config.gpio.STATUS_LED_YELLOW, GPIO.HIGH)
            elif status == "error" and config.gpio.STATUS_LED_RED:
                GPIO.output(config.gpio.STATUS_LED_RED, GPIO.HIGH)

        except Exception as e:
            self.logger.error(f"LED control error: {e}")

    async def initialize_sensors(self) -> Optional[SensorManager]:
        """Initialize all hardware sensors"""
        try:
            self.logger.info("Initializing sensors...")
            sensor_manager = SensorManager(config)

            # Perform sensor diagnostics
            diagnostics = await sensor_manager.run_diagnostics()

            if diagnostics["temperature"]["status"] == "ok":
                self.logger.info("Temperature sensor OK")
            else:
                self.logger.warning(f"Temperature sensor: {diagnostics['temperature']['error']}")

            if diagnostics["humidity"]["status"] == "ok":
                self.logger.info("Humidity sensor OK")
            else:
                self.logger.warning(f"Humidity sensor: {diagnostics['humidity']['error']}")

            if diagnostics["current"]["status"] == "ok":
                self.logger.info("Current sensor OK")
            else:
                self.logger.warning(f"Current sensor: {diagnostics['current']['error']}")

            self.logger.info("Sensor initialization complete")
            self.set_status_led("ok")
            return sensor_manager

        except Exception as e:
            self.logger.error(f"Sensor initialization failed: {e}")
            self.set_status_led("error")
            return None

    async def initialize_control(self) -> tuple:
        """Initialize control systems"""
        try:
            self.logger.info("Initializing control systems...")

            peltier = PeltierController(config.gpio.PELTIER_PWM_PIN,
                                       config.gpio.PELTIER_PWM_FREQUENCY)
            power_mgr = PowerManager(config.control_limits)
            constraint_mgr = ControlConstraints(config)
            controller = HybridController(config.optimization)
            rul_predictor = RULPredictor(config.rul)
            metrics = PerformanceMetrics()

            self.logger.info("Control systems initialized")
            self.set_status_led("ok")

            return peltier, power_mgr, constraint_mgr, controller, rul_predictor, metrics

        except Exception as e:
            self.logger.error(f"Control initialization failed: {e}")
            self.set_status_led("error")
            raise

    async def control_loop(self,
                          sensor_mgr: SensorManager,
                          peltier: PeltierController,
                          power_mgr: PowerManager,
                          constraint_mgr: ControlConstraints,
                          controller: HybridController,
                          rul_predictor: RULPredictor,
                          metrics: PerformanceMetrics):
        """Main real-time control loop"""
        self.logger.info("Starting control loop...")
        self.running = True

        loop_interval = 1.0 / config.sampling.TEMPERATURE_SAMPLE_RATE_HZ
        iteration = 0

        try:
            while self.running:
                iteration += 1

                try:
                    # Read sensors
                    sensor_data = await sensor_mgr.read_all()

                    if not sensor_data:
                        self.logger.warning("Sensor read failed")
                        await asyncio.sleep(loop_interval)
                        continue

                    current_temp = sensor_data.get("temperature")
                    current_humidity = sensor_data.get("humidity")
                    current_current = sensor_data.get("current")
                    voltage = sensor_data.get("voltage")

                    if current_temp is None:
                        self.logger.warning("Temperature reading is None")
                        continue

                    # Check constraints
                    violations = constraint_mgr.check_constraints(
                        temperature=current_temp,
                        current=current_current or 0,
                        voltage=voltage or 0
                    )

                    if violations:
                        self.logger.warning(f"Constraint violations: {violations}")
                        self.set_status_led("warning")
                        peltier.set_pwm(0)  # Safe shutdown
                        continue

                    # Run optimization controller
                    target_pwm = await controller.compute_control(
                        current_temp=current_temp,
                        target_temp=config.control_limits.TARGET_TEMP_C,
                        current_humidity=current_humidity or 0,
                        current_current=current_current or 0
                    )

                    # Power management
                    safe_pwm = power_mgr.compute_safe_pwm(
                        pwm_command=target_pwm,
                        current_current=current_current or 0,
                        current_voltage=voltage or 12.0
                    )

                    # Apply control
                    peltier.set_pwm(safe_pwm)

                    # Update RUL prediction
                    if iteration % config.rul.PREDICT_EVERY_N_SAMPLES == 0:
                        rul_data = rul_predictor.predict(
                            current_temp=current_temp,
                            current_humidity=current_humidity or 0,
                            current_current=current_current or 0,
                            pwm_command=safe_pwm
                        )

                        self.logger.info(
                            f"RUL: Health={rul_data['health_index']:.2f}, "
                            f"Status={rul_data['status']}, "
                            f"Remaining={rul_data['remaining_hours']:.1f}h"
                        )

                        # Update status LED based on health
                        if rul_data['status'] == 'healthy':
                            self.set_status_led("ok")
                        elif rul_data['status'] in ['degraded', 'warning']:
                            self.set_status_led("warning")
                        else:  # critical
                            self.set_status_led("error")

                    # Record metrics
                    metrics.add_sample(
                        setpoint=config.control_limits.TARGET_TEMP_C,
                        measurement=current_temp,
                        control_input=safe_pwm,
                        energy_used=power_mgr.total_energy_wh
                    )

                    # Log every 100 iterations (10 seconds at 10 Hz)
                    if iteration % 100 == 0:
                        self.logger.info(
                            f"T={current_temp:.2f}°C (target={config.control_limits.TARGET_TEMP_C}°C), "
                            f"I={current_current:.2f}A, PWM={safe_pwm:.1f}%, H={current_humidity:.1f}%"
                        )

                    await asyncio.sleep(loop_interval)

                except Exception as e:
                    self.logger.error(f"Loop iteration error: {e}")
                    self.set_status_led("error")
                    await asyncio.sleep(loop_interval)

        except Exception as e:
            self.logger.error(f"Control loop fatal error: {e}")
            self.set_status_led("error")
        finally:
            self.logger.info("Control loop stopped")
            peltier.set_pwm(0)  # Safe shutdown

    def signal_handler(self, signum, frame):
        """Handle shutdown signals"""
        self.logger.info(f"Received signal {signum}, shutting down...")
        self.running = False

    def cleanup(self):
        """Perform all cleanup operations"""
        self.logger.info("Cleanup starting...")
        for handler in self.cleanup_handlers:
            try:
                handler()
            except Exception as e:
                self.logger.error(f"Cleanup error: {e}")
        self.logger.info("Cleanup complete")


async def main():
    """Main entry point for Pi launcher"""

    # Validate configuration
    if not config.validate_config():
        print("❌ Configuration validation failed!")
        sys.exit(1)

    config.print_summary()

    # Create system manager
    pi_sys = PiSystemManager()

    # Register signal handlers
    signal.signal(signal.SIGINT, pi_sys.signal_handler)
    signal.signal(signal.SIGTERM, pi_sys.signal_handler)

    try:
        # Initialize GPIO
        if not pi_sys.initialize_gpio():
            print("⚠️  Continuing in simulation mode (no GPIO access)")

        # Initialize sensors
        sensor_mgr = await pi_sys.initialize_sensors()
        if not sensor_mgr:
            print("❌ Sensor initialization failed!")
            pi_sys.set_status_led("error")
            sys.exit(1)

        # Initialize control
        peltier, power_mgr, constraint_mgr, controller, rul_pred, metrics = \
            await pi_sys.initialize_control()

        print("\n✓ All systems initialized successfully!\n")

        # Run control loop
        await pi_sys.control_loop(
            sensor_mgr=sensor_mgr,
            peltier=peltier,
            power_mgr=power_mgr,
            constraint_mgr=constraint_mgr,
            controller=controller,
            rul_predictor=rul_pred,
            metrics=metrics
        )

    except KeyboardInterrupt:
        pi_sys.logger.info("Keyboard interrupt")
    except Exception as e:
        pi_sys.logger.error(f"Fatal error: {e}")
        pi_sys.set_status_led("error")
        sys.exit(1)
    finally:
        pi_sys.cleanup()


if __name__ == "__main__":
    # Run async main
    asyncio.run(main())
