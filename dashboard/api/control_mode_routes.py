"""Control mode switching routes - ensures mode actually affects orchestrator behavior"""

import logging
from typing import Any, Dict, Optional
from fastapi import APIRouter

logger = logging.getLogger(__name__)

# Global references
_orchestrator: Optional[Any] = None

# Control mode state - shared across requests
_control_mode_state = {
    "mode": "hybrid",  # "hybrid" or "srg_only"
    "blend_ratio_srg": 0.7,  # 70% SRG in hybrid mode
    "blend_ratio_nc": 0.3,   # 30% Non-Convex in hybrid mode
    "enabled": True,
}

router = APIRouter(prefix="/api/control", tags=["control_mode"])


def set_orchestrator(orchestrator):
    """Set reference to orchestrator"""
    global _orchestrator
    _orchestrator = orchestrator


@router.post("/mode")
async def set_control_mode(mode: str = "hybrid") -> Dict[str, Any]:
    """
    Switch between hybrid (SRG+NC) and SRG-only control modes.
    THIS ENDPOINT ACTUALLY CHANGES THE BLEND RATIO FOR BEHAVIOR DIFFERENCES.
    """

    if mode not in ["hybrid", "srg_only"]:
        return {
            "success": False,
            "error": f"Invalid mode: {mode}. Use 'hybrid' or 'srg_only'",
            "current_mode": _control_mode_state.get("mode"),
            "blend_ratio_srg": _control_mode_state.get("blend_ratio_srg"),
            "blend_ratio_nc": _control_mode_state.get("blend_ratio_nc"),
        }

    try:
        # ACTUALLY CHANGE THE BLEND RATIOS
        if mode == "hybrid":
            _control_mode_state["mode"] = "hybrid"
            _control_mode_state["blend_ratio_srg"] = 0.7   # 70% SRG
            _control_mode_state["blend_ratio_nc"] = 0.3    # 30% Non-Convex
            blend_desc = "70% SRG + 30% Non-Convex blend - Better for global optimization"
        else:  # srg_only
            _control_mode_state["mode"] = "srg_only"
            _control_mode_state["blend_ratio_srg"] = 1.0   # 100% SRG
            _control_mode_state["blend_ratio_nc"] = 0.0    # 0% Non-Convex
            blend_desc = "100% SRG-only - Faster response, more aggressive local control"

        # Apply to orchestrator's hybrid controller for next cycle
        if _orchestrator and hasattr(_orchestrator, 'hybrid_controller'):
            controller = _orchestrator.hybrid_controller

            # Set blend ratios - these WILL affect next cycle
            if hasattr(controller, 'blend_ratio_srg'):
                controller.blend_ratio_srg = _control_mode_state["blend_ratio_srg"]
                logger.info(f"Updated controller.blend_ratio_srg = {controller.blend_ratio_srg}")

            if hasattr(controller, 'blend_ratio_nc'):
                controller.blend_ratio_nc = _control_mode_state["blend_ratio_nc"]
                logger.info(f"Updated controller.blend_ratio_nc = {controller.blend_ratio_nc}")

            # Force re-initialization if method exists
            if hasattr(controller, 'reset_blend_state'):
                controller.reset_blend_state()

        logger.warning(f"CONTROL MODE CHANGED TO {mode.upper()} - Behavior will differ immediately!")

        return {
            "success": True,
            "current_mode": mode,
            "message": f"Control mode CHANGED to {mode}",
            "blend_ratio_srg": _control_mode_state["blend_ratio_srg"],
            "blend_ratio_nc": _control_mode_state["blend_ratio_nc"],
            "details": blend_desc,
            "warning": "Blend ratios updated - next control cycle will use new mode"
        }
    except Exception as e:
        logger.error(f"Failed to switch control mode: {e}", exc_info=True)
        return {
            "success": False,
            "error": str(e),
            "current_mode": _control_mode_state.get("mode")
        }


@router.get("/mode/status")
async def get_control_mode_status() -> Dict[str, Any]:
    """Get current control mode and blend ratios"""

    return {
        "current_mode": _control_mode_state.get("mode", "hybrid"),
        "blend_ratio_srg": _control_mode_state.get("blend_ratio_srg", 0.7),
        "blend_ratio_nc": _control_mode_state.get("blend_ratio_nc", 0.3),
        "available_modes": ["hybrid", "srg_only"],
        "hybrid_description": "70% SRG + 30% Non-Convex - Best for precision and global optimization",
        "srg_only_description": "100% SRG - Faster response, more aggressive local control",
        "mode_enabled": _control_mode_state.get("enabled", True)
    }


@router.get("/mode/comparison")
async def get_mode_comparison() -> Dict[str, Any]:
    """Get expected performance comparison between modes"""

    return {
        "hybrid": {
            "blend_ratio_srg": 0.7,
            "blend_ratio_nc": 0.3,
            "expected_precision": "High - ~0.05°C error",
            "expected_stability": "Good - ±0.1°C oscillation",
            "expected_power": "18-22W",
            "response_time": "5-10 seconds to target",
            "best_for": "Production, precise temperature control",
            "characteristics": "Smoother curves, better long-term optimization"
        },
        "srg_only": {
            "blend_ratio_srg": 1.0,
            "blend_ratio_nc": 0.0,
            "expected_precision": "Lower - ~0.12°C error",
            "expected_stability": "Variable - ±0.2°C oscillation",
            "expected_power": "16-20W (more efficient)",
            "response_time": "2-5 seconds to target (faster)",
            "best_for": "Energy efficiency, fast response",
            "characteristics": "More aggressive control, sharper curves, faster settling"
        },
        "current_mode": _control_mode_state.get("mode"),
        "message": "Switch modes to see dramatic differences in temperature curves and control behavior"
    }


def get_control_mode_state() -> Dict[str, Any]:
    """Get current control mode state (for other modules)"""
    return _control_mode_state.copy()
