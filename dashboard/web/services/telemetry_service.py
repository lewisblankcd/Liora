import json
import time
import threading
import statistics
from typing import Dict, List, Optional
from dataclasses import dataclass
from datetime import datetime
from collections import deque

import requests


@dataclass
class TelemetrySnapshot:
    """Single point-in-time telemetry snapshot from LIORA"""
    timestamp: float
    current_temperature: float
    target_temperature: float
    humidity: float
    current_draw: float
    pwm_duty: float          # stored as percent 0-100
    controller_mode: str
    health_status: str
    system_uptime: float
    vibration: float = 0.0
    ambient_temperature: float = 0.0
    door_status: int = 0
    health_index: float = 1.0
    rul_hours: float = 0.0
    degradation_rate: float = 0.0
    scenario: str = "unknown"


class TelemetryBuffer:
    """In-memory buffer for recent telemetry"""

    def __init__(self, max_size: int = 10000):
        self.max_size = max_size
        self.buffer: deque = deque(maxlen=max_size)
        self.lock = threading.Lock()

    def add_snapshot(self, snapshot: TelemetrySnapshot):
        with self.lock:
            self.buffer.append(snapshot)

    def get_recent(self, seconds: int = 60) -> List[TelemetrySnapshot]:
        with self.lock:
            current_time = time.time()
            cutoff_time = current_time - seconds
            return [s for s in self.buffer if s.timestamp > cutoff_time]

    def get_all(self) -> List[TelemetrySnapshot]:
        with self.lock:
            return list(self.buffer)

    def clear(self):
        with self.lock:
            self.buffer.clear()


class TelemetryAggregator:
    """Aggregates telemetry into statistics"""

    def __init__(self, buffer: TelemetryBuffer):
        self.buffer = buffer

    def compute_statistics(self, seconds: int = 60) -> Dict:
        snapshots = self.buffer.get_recent(seconds)

        if not snapshots:
            return self._empty_stats()

        temps = [s.current_temperature for s in snapshots]
        humidities = [s.humidity for s in snapshots]
        currents = [s.current_draw for s in snapshots]
        pwms = [s.pwm_duty for s in snapshots]
        errors = [s.target_temperature - s.current_temperature for s in snapshots]
        healths = [s.health_index for s in snapshots]

        return {
            "period_seconds": seconds,
            "snapshot_count": len(snapshots),
            "temperature": {
                "current": snapshots[-1].current_temperature,
                "target": snapshots[-1].target_temperature,
                "mean": statistics.mean(temps),
                "stdev": statistics.stdev(temps) if len(temps) > 1 else 0,
                "min": min(temps),
                "max": max(temps),
            },
            "error": {
                "current": errors[-1],
                "mean": statistics.mean(errors),
                "max_abs": max(abs(e) for e in errors),
                "stdev": statistics.stdev(errors) if len(errors) > 1 else 0,
            },
            "humidity": {
                "current": snapshots[-1].humidity,
                "mean": statistics.mean(humidities),
                "stdev": statistics.stdev(humidities) if len(humidities) > 1 else 0,
            },
            "power": {
                "current_draw_amps": snapshots[-1].current_draw,
                "mean_draw": statistics.mean(currents),
                "pwm_duty_percent": snapshots[-1].pwm_duty,
                "estimated_power_watts": self._estimate_power(snapshots[-1].pwm_duty),
            },
            "control": {
                "mode": snapshots[-1].controller_mode,
                "mean_pwm": statistics.mean(pwms),
                "pwm_variance": statistics.variance(pwms) if len(pwms) > 1 else 0,
            },
            "health": {
                "current": snapshots[-1].health_status,
                "health_index": snapshots[-1].health_index,
                "mean_health_index": statistics.mean(healths),
                "rul_hours": snapshots[-1].rul_hours,
            },
            "system": {
                "scenario": snapshots[-1].scenario,
                "uptime_seconds": snapshots[-1].system_uptime,
            },
        }

    def _empty_stats(self) -> Dict:
        return {
            "period_seconds": 0,
            "snapshot_count": 0,
            "temperature": {
                "current": 0, "target": 0, "mean": 0, "stdev": 0, "min": 0, "max": 0
            },
            "error": {
                "current": 0, "mean": 0, "max_abs": 0, "stdev": 0
            },
            "humidity": {
                "current": 0, "mean": 0, "stdev": 0
            },
            "power": {
                "current_draw_amps": 0,
                "mean_draw": 0,
                "pwm_duty_percent": 0,
                "estimated_power_watts": 0
            },
            "control": {
                "mode": "unknown",
                "mean_pwm": 0,
                "pwm_variance": 0
            },
            "health": {
                "current": "unknown",
                "health_index": 0,
                "mean_health_index": 0,
                "rul_hours": 0,
            },
            "system": {
                "scenario": "unknown",
                "uptime_seconds": 0
            },
        }

    @staticmethod
    def _estimate_power(pwm_duty_percent: float) -> float:
        base_power = 15.0
        max_cooler_power = 30.0
        return base_power + (pwm_duty_percent / 100.0) * max_cooler_power


class TelemetryService:
    """Telemetry service that reads live data from LIORA API and keeps local history"""

    def __init__(self, base_url: str = "http://127.0.0.1:8000", buffer_size: int = 10000):
        self.base_url = base_url.rstrip("/")
        self.buffer = TelemetryBuffer(buffer_size)
        self.aggregator = TelemetryAggregator(self.buffer)
        self.start_time = time.time()

    def _fetch_json(self, path: str) -> Dict:
        response = requests.get(f"{self.base_url}{path}", timeout=5)
        response.raise_for_status()
        return response.json()

    def fetch_latest_telemetry(self) -> Dict:
        """Fetch raw latest telemetry from API"""
        return self._fetch_json("/api/telemetry/latest")

    def record_from_api(self) -> Optional[TelemetrySnapshot]:
        """Pull latest telemetry from API and store in local buffer"""
        try:
            data = self.fetch_latest_telemetry()

            if "error" in data:
                return None

            sensors = data.get("sensors", {})
            control = data.get("control", {})
            health = data.get("health", {})
            scenario = data.get("scenario", {})

            pwm_raw = control.get("pwm", 0.0)
            pwm_percent = float(pwm_raw) * 100.0 if pwm_raw is not None else 0.0

            cycle = data.get("cycle", 0)
            system_uptime = cycle * 0.1  # 10 Hz assumption

            snapshot = TelemetrySnapshot(
                timestamp=time.time(),
                current_temperature=float(sensors.get("T_m", 0.0) or 0.0),
                target_temperature=4.0,
                humidity=float(sensors.get("H", 0.0) or 0.0),
                current_draw=float(sensors.get("I_p", 0.0) or 0.0),
                pwm_duty=pwm_percent,
                controller_mode=str(control.get("mode", "unknown")),
                health_status=str(health.get("status", "unknown")),
                system_uptime=system_uptime,
                vibration=float(sensors.get("V", 0.0) or 0.0),
                ambient_temperature=float(sensors.get("T_amb", 0.0) or 0.0),
                door_status=int(sensors.get("D", 0) or 0),
                health_index=float(health.get("health_index", 1.0) or 1.0),
                rul_hours=float(health.get("rul_hours", 0.0) or 0.0),
                degradation_rate=float(health.get("degradation_rate", 0.0) or 0.0),
                scenario=str(scenario.get("detected", "unknown")),
            )

            self.buffer.add_snapshot(snapshot)
            return snapshot

        except Exception as e:
            print(f"Telemetry API fetch failed: {e}")
            return None

    def get_latest_snapshot(self) -> Optional[TelemetrySnapshot]:
        """Get most recent buffered snapshot; if none, fetch one"""
        all_snapshots = self.buffer.get_all()
        if all_snapshots:
            return all_snapshots[-1]
        return self.record_from_api()

    def get_statistics(self, seconds: int = 60) -> Dict:
        return self.aggregator.compute_statistics(seconds)

    def get_time_series(self, seconds: int = 60) -> Dict[str, List]:
        snapshots = self.buffer.get_recent(seconds)

        if not snapshots:
            return {
                "timestamps": [],
                "temperatures": [],
                "targets": [],
                "humidities": [],
                "currents": [],
                "pwms": [],
                "health_indices": [],
                "rul_hours": [],
            }

        min_timestamp = snapshots[0].timestamp

        return {
            "timestamps": [s.timestamp - min_timestamp for s in snapshots],
            "temperatures": [s.current_temperature for s in snapshots],
            "targets": [s.target_temperature for s in snapshots],
            "humidities": [s.humidity for s in snapshots],
            "currents": [s.current_draw for s in snapshots],
            "pwms": [s.pwm_duty for s in snapshots],
            "health_indices": [s.health_index for s in snapshots],
            "rul_hours": [s.rul_hours for s in snapshots],
        }

    def get_energy_summary(self) -> Dict:
        snapshots = self.buffer.get_all()

        if not snapshots:
            return {
                "total_duration_hours": 0,
                "total_energy_kwh": 0,
                "average_power_watts": 0,
                "peak_power_watts": 0,
            }

        total_energy_wh = 0.0
        for i in range(1, len(snapshots)):
            time_delta = snapshots[i].timestamp - snapshots[i - 1].timestamp
            power = 15.0 + (snapshots[i].pwm_duty / 100.0) * 30.0
            energy_wh = power * (time_delta / 3600.0)
            total_energy_wh += energy_wh

        total_duration = (snapshots[-1].timestamp - snapshots[0].timestamp) / 3600.0
        avg_power = (total_energy_wh / total_duration) if total_duration > 0 else 0.0
        max_power = max(15.0 + (s.pwm_duty / 100.0) * 30.0 for s in snapshots)

        return {
            "total_duration_hours": total_duration,
            "total_energy_kwh": total_energy_wh / 1000.0,
            "average_power_watts": avg_power,
            "peak_power_watts": max_power,
        }

    def get_health_report(self) -> Dict:
        latest = self.get_latest_snapshot()

        if not latest:
            return {
                "status": "no_data",
                "issues": ["No telemetry data available"],
                "recommendations": [],
            }

        issues = []
        recommendations = []

        error = abs(latest.current_temperature - latest.target_temperature)
        if error > 2.0:
            issues.append(f"High temperature error: {error:.1f}°C")
            recommendations.append("Check cooling system performance")

        if latest.current_draw > 4.5:
            issues.append(f"High current draw: {latest.current_draw:.1f}A")
            recommendations.append("Monitor for overload conditions")

        if latest.humidity > 80:
            issues.append(f"High humidity: {latest.humidity:.1f}%")
            recommendations.append("Check for moisture ingress")

        if latest.health_status in ("warning", "critical", "degraded"):
            issues.append(f"System health is {latest.health_status}")
            recommendations.append("Inspect health degradation and RUL trend")

        return {
            "status": latest.health_status,
            "temperature_error": error,
            "current_draw": latest.current_draw,
            "humidity": latest.humidity,
            "health_index": latest.health_index,
            "rul_hours": latest.rul_hours,
            "issues": issues,
            "recommendations": recommendations,
        }

    def export_json(self, filepath: str):
        data = {
            "export_time": datetime.now().isoformat(),
            "statistics": self.get_statistics(seconds=3600),
            "energy": self.get_energy_summary(),
            "health": self.get_health_report(),
            "recent_data": self.get_time_series(seconds=3600),
        }

        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)

    def poll_forever(self, interval_seconds: float = 1.0):
        """Continuously poll the API and fill local history buffer"""
        while True:
            self.record_from_api()
            time.sleep(interval_seconds)


if __name__ == "__main__":
    service = TelemetryService()

    for _ in range(5):
        snapshot = service.record_from_api()
        if snapshot:
            print("Latest snapshot:", snapshot)
        time.sleep(1)

    print("Statistics:", json.dumps(service.get_statistics(60), indent=2))
    print("Energy:", json.dumps(service.get_energy_summary(), indent=2))
    print("Health:", json.dumps(service.get_health_report(), indent=2))