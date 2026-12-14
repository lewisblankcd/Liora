"""API routes for LIORA dashboard data"""

import asyncio
import logging
from typing import Any, Dict, Optional

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query
from fastapi.responses import HTMLResponse
from dashboard.web.dashboard_controller import DashboardController


dashboard_controller = DashboardController()




logger = logging.getLogger(__name__)

# Global references to live system components
_sensor_manager: Optional[Any] = None
_optimizer: Optional[Any] = None
_orchestrator: Optional[Any] = None
_control_mode: str = "hybrid"  # Global control mode state

router = APIRouter(prefix="/api", tags=["dashboard"])


def set_system_components(sensor_manager=None, optimizer=None, orchestrator=None):
    """Set references to live system components for API access."""
    global _sensor_manager, _optimizer, _orchestrator
    _sensor_manager = sensor_manager
    _optimizer = optimizer
    _orchestrator = orchestrator


def set_control_mode(mode: str):
    """Set control mode on the hybrid controller"""
    global _control_mode
    _control_mode = mode

    logger.info(f"Setting control mode to: {mode}")

    # Update orchestrator's hybrid controller using its set_control_mode method
    if _orchestrator and hasattr(_orchestrator, 'hybrid_controller'):
        controller = _orchestrator.hybrid_controller
        try:
            # Use the controller's set_control_mode method (defined in HybridController)
            if hasattr(controller, 'set_control_mode'):
                success = controller.set_control_mode(mode)
                logger.info(f"Called controller.set_control_mode('{mode}') -> success: {success}")
            else:
                # Fallback: set _control_mode directly
                controller._control_mode = mode
                logger.info(f"Set controller._control_mode = '{mode}' directly")

            # Verify the mode was set
            if hasattr(controller, 'get_control_mode'):
                actual_mode = controller.get_control_mode()
                logger.info(f"Controller mode verified: {actual_mode}")
            elif hasattr(controller, '_control_mode'):
                logger.info(f"Controller._control_mode = {controller._control_mode}")

        except Exception as e:
            logger.warning(f"Could not update hybrid controller: {e}")

    return mode


def get_control_mode() -> str:
    """Get current control mode"""
    global _control_mode
    return _control_mode


def _latest_telemetry() -> Optional[Dict[str, Any]]:
    """Get latest telemetry from orchestrator history or by running one cycle."""
    if _orchestrator is None:
        return None

    history = _orchestrator.get_telemetry_history()
    if history:
        return history[-1]

    try:
        return _orchestrator.run_control_cycle()
    except Exception as e:
        logger.error(f"Failed to get latest telemetry: {e}", exc_info=True)
        return None


def _safe_get(d: Optional[Dict[str, Any]], key: str, default=None):
    if isinstance(d, dict):
        return d.get(key, default)
    return default

@router.get("/dashboard", response_class=HTMLResponse)
async def dashboard():
    """Render HTML dashboard from live telemetry"""
    telemetry = _latest_telemetry()
    return dashboard_controller.render_dashboard(telemetry)

@router.get("/telemetry")
async def get_telemetry() -> Dict[str, Any]:
    """Get real-time telemetry snapshot from LIORA."""
    telemetry = _latest_telemetry()

    if telemetry is None:
        return {
            "status": "unavailable",
            "message": "Orchestrator not initialized",
        }

    sensors = telemetry.get("sensors", {})
    control = telemetry.get("control", {})
    health = telemetry.get("health", {})
    scenario = telemetry.get("scenario", {})
    validation = telemetry.get("validation", {})
    features = telemetry.get("features", {})

    return {
        "timestamp": telemetry.get("timestamp"),
        "cycle": telemetry.get("cycle"),
        "duration_ms": telemetry.get("duration_ms"),

        # Add current control mode for dashboard comparison
        "api_control_mode": get_control_mode(),

        "scenario": {
            "detected": scenario.get("detected"),
            "indicators": scenario.get("indicators", []),
        },

        "sensors": {
            "T_m": sensors.get("T_m"),
            "H": sensors.get("H"),
            "V": sensors.get("V"),
            "I_p": sensors.get("I_p"),
            "T_amb": sensors.get("T_amb"),
            "D": sensors.get("D"),
        },

        "control": {
            "pwm": control.get("pwm"),
            "mode": control.get("mode"),
            "srg_output": control.get("srg_output"),
            "nc_output": control.get("nc_output"),
            "blend_ratio": control.get("blend_ratio"),
            # BOTH outputs for comparison graphs
            "hybrid_control": control.get("hybrid_control"),
            "srg_only_control": control.get("srg_only_control"),
            "blend_cycle": control.get("blend_cycle", False),
            "nc_backend": control.get("nc_backend"),
            "nc_initial_cost": control.get("nc_initial_cost"),
            "nc_final_cost": control.get("nc_final_cost"),
            "nc_improvement": control.get("nc_improvement"),
            "nc_improvement_percent": control.get("nc_improvement_percent"),
            "nc_predicted_temperature": control.get("nc_predicted_temperature"),
            "nc_predicted_current": control.get("nc_predicted_current"),
            "nc_temperature_violation": control.get("nc_temperature_violation"),
            "nc_current_violation": control.get("nc_current_violation"),
        },

        "health": {
            "health_index": health.get("health_index"),
            "status": health.get("status"),
            "rul_hours": health.get("rul_hours"),
            "degradation_rate": health.get("degradation_rate"),
        },

        "features": features,
        "validation": validation,
    }


@router.get("/telemetry/latest")
async def get_latest_telemetry() -> Dict[str, Any]:
    """Alias endpoint for latest telemetry."""
    telemetry = _latest_telemetry()
    if telemetry is None:
        return {"error": "Orchestrator not initialized"}
    return telemetry


@router.get("/telemetry/history")
async def get_telemetry_history(limit: int = 100) -> Dict[str, Any]:
    """Get recent telemetry history."""
    if _orchestrator is None:
        return {"error": "Orchestrator not initialized", "history": []}

    history = _orchestrator.get_telemetry_history()
    return {
        "count": min(len(history), limit),
        "history": history[-limit:],
    }


@router.get("/rul/summary")
async def get_rul_summary() -> Dict[str, Any]:
    """Get RUL summary from live predictor."""
    if _orchestrator is None or not hasattr(_orchestrator, "rul_predictor"):
        return {"error": "RUL predictor not initialized"}

    return _orchestrator.rul_predictor.get_summary()


@router.get("/rul/detailed")
async def get_rul_detailed() -> Dict[str, Any]:
    """Get detailed latest RUL prediction."""
    if _orchestrator is None or not hasattr(_orchestrator, "rul_predictor"):
        return {"error": "RUL predictor not initialized"}

    latest = _orchestrator.rul_predictor.last_prediction
    if latest is None:
        return {
            "status": "no_prediction_yet",
            "message": "System is initializing",
        }

    return latest


@router.get("/health/dashboard")
async def get_health_dashboard() -> Dict[str, Any]:
    """Get compact health dashboard view."""
    if _orchestrator is None or not hasattr(_orchestrator, "rul_predictor"):
        return {"error": "RUL predictor not initialized"}

    summary = _orchestrator.rul_predictor.get_summary()
    latest = _orchestrator.rul_predictor.last_prediction or {}

    return {
        "overall_health": summary.get("avg_health", 1.0),
        "status": latest.get("status", "unknown"),
        "remaining_life": {
            "hours": latest.get("rul_hours", latest.get("remaining_hours")),
            "days": latest.get("remaining_days"),
            "percentage": latest.get("health_index", 1.0) * 100,
        },
        "alerts": {
            "warning": latest.get("is_warning", False),
            "critical": latest.get("is_critical", False),
        },
        "stress_summary": {
            "temperature": latest.get("temp_stress_factor", 1.0),
            "current": latest.get("current_stress_factor", 1.0),
            "thermal_cycling": latest.get("cycling_stress_factor", 1.0),
            "humidity": latest.get("humidity_stress_factor", 1.0),
        },
        "operational": {
            "hours": summary.get("total_operational_hours", 0.0),
            "samples_processed": summary.get("total_samples_processed", 0),
        },
    }


@router.post("/control/mode")
async def switch_control_mode(mode: str = "hybrid") -> Dict[str, Any]:
    """Switch between hybrid and srg_only control modes

    - hybrid: 70% SRG + 30% Non-Convex every 10 cycles (best precision)
    - srg_only: Fast local gradient descent only (best speed/efficiency)
    """

    if mode not in ["hybrid", "srg_only"]:
        return {
            "success": False,
            "error": f"Invalid mode '{mode}'. Use 'hybrid' or 'srg_only'",
            "current_mode": get_control_mode()
        }

    # Actually set the mode on the optimizer
    set_control_mode(mode)

    return {
        "success": True,
        "current_mode": get_control_mode(),
        "message": f"Switched to {mode} mode",
        "description": {
            "hybrid": "70% SRG + 30% Non-Convex blend every 10 cycles - Best for global optimization",
            "srg_only": "Fast local gradient descent - Best for energy efficiency and response time"
        }[mode]
    }


@router.get("/control/mode/status")
async def get_control_mode_status() -> Dict[str, Any]:
    """Get current control mode and available options"""

    current = get_control_mode()

    return {
        "current_mode": current,
        "available_modes": ["hybrid", "srg_only"],
        "descriptions": {
            "hybrid": "70% SRG + 30% Non-Convex blend every 10 cycles - Best for global optimization",
            "srg_only": "Fast local gradient descent - Best for energy efficiency and response time"
        },
        "mode_active": current
    }


@router.get("/sensors/current")
async def get_current_sensors() -> Dict[str, Any]:
    """Get current sensor readings from latest telemetry."""
    telemetry = _latest_telemetry()
    if telemetry is None:
        return {"error": "Orchestrator not initialized"}

    return telemetry.get("sensors", {})


@router.get("/analytics/energy")
async def get_energy_analytics() -> Dict[str, Any]:
    """Estimate energy analytics from telemetry history."""
    if _orchestrator is None:
        return {"error": "Orchestrator not initialized"}

    history = _orchestrator.get_telemetry_history()
    if not history:
        return {
            "total_wh": 0.0,
            "peak_power_w": 0.0,
            "avg_power_w": 0.0,
            "efficiency_percent": 0.0,
        }

    powers = []
    for item in history:
        sensors = item.get("sensors", {})
        control = item.get("control", {})
        current = sensors.get("I_p") or 0.0
        pwm = control.get("pwm") or 0.0
        voltage = 12.0
        power = float(current) * voltage * float(pwm)
        powers.append(power)

    avg_power = sum(powers) / len(powers)
    peak_power = max(powers)
    total_hours = len(powers) * 0.1 / 3600.0  # 10 Hz
    total_wh = avg_power * total_hours

    return {
        "total_wh": round(total_wh, 4),
        "peak_power_w": round(peak_power, 4),
        "avg_power_w": round(avg_power, 4),
        "efficiency_percent": round(max(0.0, min(100.0, 100.0 - (avg_power / 120.0) * 100.0)), 2),
    }


@router.get("/analytics/thermal")
async def get_thermal_analytics() -> Dict[str, Any]:
    """Compute thermal analytics from telemetry history."""
    if _orchestrator is None:
        return {"error": "Orchestrator not initialized"}

    history = _orchestrator.get_telemetry_history()
    if not history:
        return {
            "avg_temp_c": 0.0,
            "temp_stability": 0.0,
            "cooling_rate": 0.0,
            "overshoot_count": 0,
        }

    temps = [
        item.get("sensors", {}).get("T_m")
        for item in history
        if item.get("sensors", {}).get("T_m") is not None
    ]

    if not temps:
        return {
            "avg_temp_c": 0.0,
            "temp_stability": 0.0,
            "cooling_rate": 0.0,
            "overshoot_count": 0,
        }

    avg_temp = sum(temps) / len(temps)
    variance = sum((t - avg_temp) ** 2 for t in temps) / len(temps)
    temp_stability = max(0.0, 1.0 - min(variance / 10.0, 1.0))

    if len(temps) >= 2:
        cooling_rate = (temps[-1] - temps[0]) / len(temps)
    else:
        cooling_rate = 0.0

    overshoot_count = sum(1 for t in temps if t < 2.0 or t > 6.0)

    return {
        "avg_temp_c": round(avg_temp, 4),
        "temp_stability": round(temp_stability, 4),
        "cooling_rate": round(cooling_rate, 6),
        "overshoot_count": overshoot_count,
    }


@router.get("/logs/recent")
async def get_recent_logs(limit: int = 100) -> Dict[str, Any]:
    """Expose recent telemetry as lightweight operational logs."""
    if _orchestrator is None:
        return {"logs": [], "total": 0, "limit": limit}

    history = _orchestrator.get_telemetry_history()[-limit:]
    logs = []

    for item in history:
        logs.append(
            {
                "timestamp": item.get("timestamp"),
                "cycle": item.get("cycle"),
                "scenario": _safe_get(item.get("scenario"), "detected"),
                "health_status": _safe_get(item.get("health"), "status"),
                "health_index": _safe_get(item.get("health"), "health_index"),
                "pwm": _safe_get(item.get("control"), "pwm"),
                "anomalies": _safe_get(item.get("validation"), "anomalies", []),
            }
        )

    return {
        "logs": logs,
        "total": len(logs),
        "limit": limit,
    }


@router.get("/control/mode/status")
async def get_control_mode_status() -> Dict[str, Any]:
    """Get current control mode and available options"""

    current = get_control_mode()

    return {
        "current_mode": current,
        "available_modes": ["hybrid", "srg_only"],
        "descriptions": {
            "hybrid": "70% SRG + 30% Non-Convex blend every 10 cycles - Best for global optimization",
            "srg_only": "Fast local gradient descent - Best for energy efficiency and response time"
        },
        "mode_active": current
    }


@router.websocket("/ws/telemetry")
async def websocket_telemetry(websocket: WebSocket):
    """WebSocket for live telemetry streaming."""
    await websocket.accept()

    try:
        while True:
            # Advance the real orchestrator on every streaming interval.
            # _latest_telemetry() intentionally returns the cached latest
            # sample once history exists, which would otherwise freeze the
            # live dashboard after its first observation.
            telemetry = None
            if _orchestrator is not None:
                try:
                    telemetry = _orchestrator.run_control_cycle()
                except Exception as exc:
                    logger.error(
                        "Live control cycle failed: %s",
                        exc,
                        exc_info=True,
                    )
            if telemetry is None:
                await websocket.send_json(
                    {
                        "type": "error",
                        "data": {"message": "Orchestrator not initialized"},
                    }
                )
            else:
                await websocket.send_json(
                    {
                        "type": "telemetry",
                        "data": telemetry,
                    }
                )

            await asyncio.sleep(0.25)

    except WebSocketDisconnect:
        logger.info("Telemetry websocket disconnected")
    except Exception as e:
        logger.error(f"Telemetry websocket error: {e}", exc_info=True)
        await websocket.close(code=1011)
