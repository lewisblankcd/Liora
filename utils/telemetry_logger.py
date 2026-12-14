

import json
import logging
import csv
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional
from threading import Lock


class TelemetryLogger:
    """Log all system telemetry including sensors, control, and RUL predictions"""

    def __init__(self, log_dir: str = "logs/telemetry"):
        self.log_dir = Path(log_dir)
        self.log_dir.mkdir(parents=True, exist_ok=True)

        self.lock = Lock()

        # JSON log for full telemetry
        self.json_log_path = self.log_dir / "telemetry_full.jsonl"

        # CSV logs for specific metrics
        self.sensors_csv_path = self.log_dir / "sensors.csv"
        self.rul_csv_path = self.log_dir / "rul_predictions.csv"
        self.control_csv_path = self.log_dir / "control_commands.csv"

        # Initialize CSV headers
        self._init_csv_files()

        self.logger = logging.getLogger("liora.telemetry")
        self.logger.setLevel(logging.INFO)

        handler = logging.FileHandler(self.log_dir / "telemetry.log")
        formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
        handler.setFormatter(formatter)
        self.logger.addHandler(handler)

        self.logger.info("TelemetryLogger initialized")

    def _init_csv_files(self):
        """Initialize CSV files with headers"""

        # Sensors CSV
        if not self.sensors_csv_path.exists():
            with open(self.sensors_csv_path, 'w', newline='') as f:
                writer = csv.writer(f)
                writer.writerow([
                    'timestamp', 'temperature_c', 'humidity_percent',
                    'current_a', 'voltage_v', 'sample_number'
                ])

        # RUL CSV
        if not self.rul_csv_path.exists():
            with open(self.rul_csv_path, 'w', newline='') as f:
                writer = csv.writer(f)
                writer.writerow([
                    'timestamp', 'health_index', 'degradation_score', 'status',
                    'remaining_hours', 'remaining_days', 'temp_stress',
                    'current_stress', 'cycling_stress', 'humidity_stress',
                    'temp_deviation_c', 'thermal_stability',
                    'degradation_rate_per_hour', 'prediction_id'
                ])

        # Control CSV
        if not self.control_csv_path.exists():
            with open(self.control_csv_path, 'w', newline='') as f:
                writer = csv.writer(f)
                writer.writerow([
                    'timestamp', 'pwm_command_percent', 'target_temp_c',
                    'current_temp_c', 'error_c', 'sample_number'
                ])

    def log_sensor_data(self, sensor_data: Dict[str, Any], sample_number: int):
        """Log sensor telemetry"""
        with self.lock:
            try:
                timestamp = datetime.now().isoformat()

                # JSON log
                with open(self.json_log_path, 'a') as f:
                    log_entry = {
                        "type": "sensor",
                        "timestamp": timestamp,
                        "sample_number": sample_number,
                        "data": sensor_data
                    }
                    f.write(json.dumps(log_entry) + "\n")

                # CSV log
                with open(self.sensors_csv_path, 'a', newline='') as f:
                    writer = csv.writer(f)
                    writer.writerow([
                        timestamp,
                        sensor_data.get('temperature', 0.0),
                        sensor_data.get('humidity', 0.0),
                        sensor_data.get('current', 0.0),
                        sensor_data.get('voltage', 12.0),
                        sample_number
                    ])
            except Exception as e:
                self.logger.error(f"Sensor logging error: {e}")

    def log_rul_prediction(self, rul_data: Dict[str, Any]):
        """Log RUL prediction with all variables"""
        with self.lock:
            try:
                timestamp = datetime.now().isoformat()

                # JSON log - full detail
                with open(self.json_log_path, 'a') as f:
                    log_entry = {
                        "type": "rul_prediction",
                        "timestamp": timestamp,
                        "data": rul_data
                    }
                    f.write(json.dumps(log_entry) + "\n")

                # CSV log - key metrics
                with open(self.rul_csv_path, 'a', newline='') as f:
                    writer = csv.writer(f)
                    writer.writerow([
                        timestamp,
                        rul_data.get('health_index', 1.0),
                        rul_data.get('degradation_score', 0.0),
                        rul_data.get('status', 'unknown'),
                        rul_data.get('remaining_hours', 0.0),
                        rul_data.get('remaining_days', 0.0),
                        rul_data.get('temp_stress_factor', 1.0),
                        rul_data.get('current_stress_factor', 1.0),
                        rul_data.get('cycling_stress_factor', 1.0),
                        rul_data.get('humidity_stress_factor', 1.0),
                        rul_data.get('temp_deviation_from_optimal_c', 0.0),
                        rul_data.get('thermal_stability', 1.0),
                        rul_data.get('degradation_rate_per_hour', 0.0),
                        rul_data.get('prediction_id', 0),
                    ])

                self.logger.info(
                    f"RUL: Health={rul_data['health_index']:.3f}, "
                    f"Status={rul_data['status']}, "
                    f"Remaining={rul_data['remaining_days']:.1f}d"
                )
            except Exception as e:
                self.logger.error(f"RUL logging error: {e}")

    def log_control_command(self,
                            pwm_percent: float,
                            target_temp: float,
                            current_temp: float,
                            sample_number: int):
        """Log control commands"""
        with self.lock:
            try:
                timestamp = datetime.now().isoformat()
                error = target_temp - current_temp

                # JSON log
                with open(self.json_log_path, 'a') as f:
                    log_entry = {
                        "type": "control_command",
                        "timestamp": timestamp,
                        "sample_number": sample_number,
                        "pwm_percent": pwm_percent,
                        "target_temp_c": target_temp,
                        "current_temp_c": current_temp,
                        "error_c": error
                    }
                    f.write(json.dumps(log_entry) + "\n")

                # CSV log
                with open(self.control_csv_path, 'a', newline='') as f:
                    writer = csv.writer(f)
                    writer.writerow([
                        timestamp,
                        pwm_percent,
                        target_temp,
                        current_temp,
                        error,
                        sample_number
                    ])
            except Exception as e:
                self.logger.error(f"Control logging error: {e}")

    def get_statistics(self) -> Dict[str, Any]:
        """Calculate statistics from logged data"""
        try:
            import pandas as pd

            stats = {}

            # Sensor statistics
            if self.sensors_csv_path.exists():
                df = pd.read_csv(self.sensors_csv_path)
                if len(df) > 0:
                    stats['sensors'] = {
                        'temperature': {
                            'mean': float(df['temperature_c'].mean()),
                            'std': float(df['temperature_c'].std()),
                            'min': float(df['temperature_c'].min()),
                            'max': float(df['temperature_c'].max()),
                        },
                        'humidity': {
                            'mean': float(df['humidity_percent'].mean()),
                            'std': float(df['humidity_percent'].std()),
                        },
                        'current': {
                            'mean': float(df['current_a'].mean()),
                            'std': float(df['current_a'].std()),
                        },
                        'samples': len(df)
                    }

            # RUL statistics
            if self.rul_csv_path.exists():
                df = pd.read_csv(self.rul_csv_path)
                if len(df) > 0:
                    stats['rul'] = {
                        'health_index': {
                            'current': float(df['health_index'].iloc[-1]),
                            'mean': float(df['health_index'].mean()),
                            'min': float(df['health_index'].min()),
                        },
                        'degradation_rate': float(df['degradation_rate_per_hour'].mean()),
                        'latest_status': str(df['status'].iloc[-1]),
                        'predictions': len(df)
                    }

            return stats
        except ImportError:
            self.logger.warning("pandas not available for statistics")
            return {"error": "pandas required for statistics"}
        except Exception as e:
            self.logger.error(f"Statistics error: {e}")
            return {"error": str(e)}

    def export_report(self, filepath: Optional[str] = None) -> str:
        """Generate and export telemetry report"""
        if filepath is None:
            filepath = self.log_dir / f"telemetry_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"

        report = {
            'generated': datetime.now().isoformat(),
            'log_directory': str(self.log_dir),
            'statistics': self.get_statistics(),
            'files': {
                'sensors_csv': str(self.sensors_csv_path),
                'rul_csv': str(self.rul_csv_path),
                'control_csv': str(self.control_csv_path),
                'telemetry_jsonl': str(self.json_log_path),
            }
        }

        with open(filepath, 'w') as f:
            json.dump(report, f, indent=2)

        self.logger.info(f"Report exported to {filepath}")
        return str(filepath)


# Global logger instance
_telemetry_logger: Optional[TelemetryLogger] = None


def get_telemetry_logger() -> TelemetryLogger:
    """Get or create global telemetry logger"""
    global _telemetry_logger
    if _telemetry_logger is None:
        _telemetry_logger = TelemetryLogger()
    return _telemetry_logger


if __name__ == "__main__":
    logger = TelemetryLogger()
    logger.log_sensor_data({
        'temperature': 4.2,
        'humidity': 45.3,
        'current': 2.1,
        'voltage': 12.0
    }, 1)

    logger.log_rul_prediction({
        'health_index': 0.95,
        'degradation_score': 0.05,
        'status': 'healthy',
        'remaining_hours': 8000,
        'remaining_days': 333,
        'temp_stress_factor': 1.2,
        'current_stress_factor': 1.0,
        'cycling_stress_factor': 1.0,
        'humidity_stress_factor': 1.1,
        'temp_deviation_from_optimal_c': 0.2,
        'thermal_stability': 0.95,
        'degradation_rate_per_hour': 0.00001,
        'prediction_id': 1,
    })

    print("✓ Telemetry logging test complete")
    print(f"Logs location: {logger.log_dir}")
