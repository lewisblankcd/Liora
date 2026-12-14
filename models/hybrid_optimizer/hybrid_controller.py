"""Maintenance-aware hybrid controller for LIORA.

SRG is the predictive-maintenance estimator (in RULPredictor).

This controller:
1. Uses the SRG-predicted degradation rate in a fast local policy every cycle.
2. Invokes the Rust non-convex global search every N cycles.
3. Captures non-convex objective and constraint telemetry for validation.
4. Supports both SRG-only and Hybrid operating modes.
5. Does not inject artificial oscillation.
"""

import logging
from typing import Dict, Any

import numpy as np

logger = logging.getLogger(__name__)


class HybridController:
    def __init__(self, config: dict):
        self.config = config
        self.opt = config.get("optimization", {})

        self._control_step = 0
        self._control_mode = "hybrid"

        hybrid_cfg = self.opt.get("hybrid", {})

        self.blend = float(
            hybrid_cfg.get("srg_weight", 0.7)
        )

        self.nc_every = int(
            hybrid_cfg.get(
                "non_convex_every_n_cycles",
                10,
            )
        )

        self.previous_control = 0.0

        self.last_nc_control = None

        # ---------------------------------------------------------
        # Last non-convex telemetry values.
        # These remain available between optimization cycles.
        # ---------------------------------------------------------

        self.last_nc_initial_cost = None
        self.last_nc_final_cost = None
        self.last_nc_improvement = None
        self.last_nc_improvement_percent = None

        self.last_nc_predicted_temperature = None
        self.last_nc_predicted_current = None

        self.last_nc_temperature_violation = None
        self.last_nc_current_violation = None

        self.non_convex = None
        self.nc_backend = "UNAVAILABLE"

        # ---------------------------------------------------------
        # Rust non-convex optimizer
        # ---------------------------------------------------------

        try:
            import non_convex_optimizer

            nc_cfg = self.opt.get(
                "non_convex",
                {},
            )

            self.non_convex = (
                non_convex_optimizer.NonConvexOptimizer(
                    int(
                        nc_cfg.get(
                            "population_size",
                            20,
                        )
                    ),
                    int(
                        nc_cfg.get(
                            "generations",
                            100,
                        )
                    ),
                    float(
                        nc_cfg.get(
                            "temperature",
                            100.0,
                        )
                    ),
                    float(
                        nc_cfg.get(
                            "cooling_rate",
                            0.95,
                        )
                    ),
                )
            )

            # Check whether the new telemetry API is available.
            if hasattr(
                self.non_convex,
                "optimize_with_telemetry",
            ):
                self.nc_backend = (
                    "RUST_GA_SA_TELEMETRY"
                )
            else:
                self.nc_backend = "RUST_GA_SA"

        except Exception as exc:
            logger.warning(
                "Non-convex Rust optimizer unavailable: %s",
                exc,
            )

    # -------------------------------------------------------------
    # Control mode management
    # -------------------------------------------------------------

    def set_control_mode(self, mode):
        if mode not in (
            "hybrid",
            "srg_only",
        ):
            return False

        self._control_mode = mode
        return True

    def get_control_mode(self):
        return self._control_mode

    # -------------------------------------------------------------
    # Safe extraction helper
    # -------------------------------------------------------------

    @staticmethod
    def _get(
        d,
        *names,
        default=0.0,
    ):
        for name in names:
            if (
                isinstance(d, dict)
                and name in d
                and d[name] is not None
            ):
                try:
                    return float(d[name])

                except (
                    TypeError,
                    ValueError,
                ):
                    pass

        return float(default)

    # -------------------------------------------------------------
    # Main controller
    # -------------------------------------------------------------

    def compute_optimal_control(
        self,
        processed_data: Dict[str, Any],
        measurement_vector=None,
        maintenance=None,
    ):
        self._control_step += 1

        measurement_vector = (
            measurement_vector or {}
        )

        maintenance = maintenance or {}

        # ---------------------------------------------------------
        # Configuration
        # ---------------------------------------------------------

        control_cfg = self.config.get(
            "control",
            {},
        )

        target = float(
            control_cfg.get(
                "target_temperature_c",
                4.0,
            )
        )

        min_temp = float(
            control_cfg.get(
                "min_temperature_c",
                0.0,
            )
        )

        max_temp = float(
            control_cfg.get(
                "max_temperature_c",
                8.0,
            )
        )

        max_current = float(
            control_cfg.get(
                "max_current_a",
                5.0,
            )
        )

        # ---------------------------------------------------------
        # Measurements
        # ---------------------------------------------------------

        temp = self._get(
            measurement_vector,
            "T_m",
            "temperature_c",
            default=target,
        )

        ambient = self._get(
            measurement_vector,
            "T_amb",
            "ambient_temperature_c",
            default=25.0,
        )

        current = self._get(
            measurement_vector,
            "I_p",
            "current_a",
            default=0.0,
        )

        vibration = self._get(
            measurement_vector,
            "V",
            "vibration",
            default=0.0,
        )

        door = self._get(
            measurement_vector,
            "D",
            "door_status",
            default=0.0,
        )

        degradation = max(
            0.0,
            self._get(
                maintenance,
                "degradation_rate",
                default=0.0,
            ),
        )

        # ---------------------------------------------------------
        # SRG-informed local maintenance policy
        # ---------------------------------------------------------

        error = max(
            0.0,
            temp - target,
        )

        ambient_ff = (
            max(
                0.0,
                ambient - target,
            )
            / 50.0
        )

        wear_penalty = min(
            0.25,
            degradation * 2.0e4,
        )

        srg_informed = float(
            np.clip(
                0.18 * error
                + ambient_ff
                + 0.08 * door
                - wear_penalty,
                0.0,
                1.0,
            )
        )

        # ---------------------------------------------------------
        # Default telemetry state
        # ---------------------------------------------------------

        nc_control = self.last_nc_control

        nc_initial_cost = (
            self.last_nc_initial_cost
        )

        nc_final_cost = (
            self.last_nc_final_cost
        )

        nc_improvement = (
            self.last_nc_improvement
        )

        nc_improvement_percent = (
            self.last_nc_improvement_percent
        )

        nc_predicted_temperature = (
            self.last_nc_predicted_temperature
        )

        nc_predicted_current = (
            self.last_nc_predicted_current
        )

        nc_temperature_violation = (
            self.last_nc_temperature_violation
        )

        nc_current_violation = (
            self.last_nc_current_violation
        )

        blend_cycle = False

        # ---------------------------------------------------------
        # Run non-convex optimization every N cycles
        # ---------------------------------------------------------

        if (
            self.non_convex is not None
            and self._control_step
            % self.nc_every
            == 0
        ):
            constraints = (
                min_temp,
                max_temp,
                max_current,
            )

            try:
                # -------------------------------------------------
                # Preferred telemetry-enabled API
                # -------------------------------------------------

                if hasattr(
                    self.non_convex,
                    "optimize_with_telemetry",
                ):
                    result = (
                        self.non_convex
                        .optimize_with_telemetry(
                            temp,
                            ambient,
                            current,
                            vibration,
                            door,
                            target,
                            constraints,
                            degradation,
                            self.previous_control,
                        )
                    )

                    nc_control = float(
                        result.control
                    )

                    nc_initial_cost = float(
                        result.initial_cost
                    )

                    nc_final_cost = float(
                        result.final_cost
                    )

                    nc_improvement = float(
                        result.improvement
                    )

                    nc_improvement_percent = float(
                        result.improvement_percent
                    )

                    nc_predicted_temperature = float(
                        result.predicted_temperature
                    )

                    nc_predicted_current = float(
                        result.predicted_current
                    )

                    nc_temperature_violation = float(
                        result.temperature_violation
                    )

                    nc_current_violation = float(
                        result.current_violation
                    )

                # -------------------------------------------------
                # Backward-compatible fallback
                # -------------------------------------------------

                else:
                    nc_control = float(
                        self.non_convex.optimize(
                            temp,
                            ambient,
                            current,
                            vibration,
                            door,
                            target,
                            constraints,
                            degradation,
                            self.previous_control,
                        )
                    )

                    nc_initial_cost = None
                    nc_final_cost = None
                    nc_improvement = None
                    nc_improvement_percent = None

                    nc_predicted_temperature = None
                    nc_predicted_current = None

                    nc_temperature_violation = None
                    nc_current_violation = None

                # -------------------------------------------------
                # Store last successful NC result
                # -------------------------------------------------

                self.last_nc_control = (
                    nc_control
                )

                self.last_nc_initial_cost = (
                    nc_initial_cost
                )

                self.last_nc_final_cost = (
                    nc_final_cost
                )

                self.last_nc_improvement = (
                    nc_improvement
                )

                self.last_nc_improvement_percent = (
                    nc_improvement_percent
                )

                self.last_nc_predicted_temperature = (
                    nc_predicted_temperature
                )

                self.last_nc_predicted_current = (
                    nc_predicted_current
                )

                self.last_nc_temperature_violation = (
                    nc_temperature_violation
                )

                self.last_nc_current_violation = (
                    nc_current_violation
                )

                blend_cycle = True

            except Exception as exc:
                logger.error(
                    "Non-convex optimization failed: %s",
                    exc,
                )

                nc_control = None
                blend_cycle = False

        # ---------------------------------------------------------
        # Hybrid blending
        # ---------------------------------------------------------

        hybrid = srg_informed

        if (
            blend_cycle
            and nc_control is not None
        ):
            hybrid = (
                self.blend
                * srg_informed
                + (
                    1.0
                    - self.blend
                )
                * nc_control
            )

        hybrid = float(
            np.clip(
                hybrid,
                0.0,
                1.0,
            )
        )

        # ---------------------------------------------------------
        # Select active controller
        # ---------------------------------------------------------

        if (
            self._control_mode
            == "srg_only"
        ):
            active = srg_informed
        else:
            active = hybrid

        active = float(
            np.clip(
                active,
                0.0,
                1.0,
            )
        )

        self.previous_control = active

        # ---------------------------------------------------------
        # Mode label
        # ---------------------------------------------------------

        if (
            self._control_mode
            == "srg_only"
        ):
            mode_label = (
                "SRG_PDM_LOCAL"
            )

        elif blend_cycle:
            mode_label = (
                "HYBRID_BLEND"
            )

        else:
            mode_label = (
                "SRG_PDM_LOCAL"
            )

        # ---------------------------------------------------------
        # Return full controller + IEEE telemetry
        # ---------------------------------------------------------

        return {
            # Active controller
            "control": active,
            "mode": mode_label,

            # Control trajectories
            "srg_output": srg_informed,
            "srg_only_control": srg_informed,

            "nc_output": nc_control,

            "hybrid_control": hybrid,

            # Hybrid configuration
            "blend_ratio": (
                self.blend,
                1.0 - self.blend,
            ),

            "blend_cycle": blend_cycle,

            "cycle_number":
                self._control_step,

            "nc_backend":
                self.nc_backend,

            # Maintenance prediction
            "predicted_degradation_rate":
                degradation,

            # ---------------------------------------------
            # Non-convex objective telemetry
            # ---------------------------------------------

            "nc_initial_cost":
                nc_initial_cost,

            "nc_final_cost":
                nc_final_cost,

            "nc_improvement":
                nc_improvement,

            "nc_improvement_percent":
                nc_improvement_percent,

            # ---------------------------------------------
            # Non-convex predicted state
            # ---------------------------------------------

            "nc_predicted_temperature":
                nc_predicted_temperature,

            "nc_predicted_current":
                nc_predicted_current,

            # ---------------------------------------------
            # Constraint telemetry
            # ---------------------------------------------

            "nc_temperature_violation":
                nc_temperature_violation,

            "nc_current_violation":
                nc_current_violation,
        }

    # -------------------------------------------------------------
    # Async compatibility wrapper
    # -------------------------------------------------------------

    async def compute_control(
        self,
        current_temp,
        target_temp,
        current_humidity=0.0,
        current_current=0.0,
        ambient_temp=25.0,
        vibration=0.0,
        door=0.0,
        degradation_rate=0.0,
    ):
        measurement_vector = {
            "T_m": current_temp,
            "H": current_humidity,
            "I_p": current_current,
            "T_amb": ambient_temp,
            "V": vibration,
            "D": door,
        }

        old_target = (
            self.config
            .get(
                "control",
                {},
            )
            .get(
                "target_temperature_c",
                4.0,
            )
        )

        self.config.setdefault(
            "control",
            {},
        )[
            "target_temperature_c"
        ] = target_temp

        try:
            result = (
                self.compute_optimal_control(
                    {},
                    measurement_vector,
                    {
                        "degradation_rate":
                            degradation_rate,
                    },
                )
            )

            return result[
                "control"
            ]

        finally:
            self.config[
                "control"
            ][
                "target_temperature_c"
            ] = old_target

    # -------------------------------------------------------------
    # Reset controller
    # -------------------------------------------------------------

    def reset(self):
        self._control_step = 0
        self.previous_control = 0.0

        self.last_nc_control = None

        self.last_nc_initial_cost = None
        self.last_nc_final_cost = None
        self.last_nc_improvement = None
        self.last_nc_improvement_percent = None

        self.last_nc_predicted_temperature = None
        self.last_nc_predicted_current = None

        self.last_nc_temperature_violation = None
        self.last_nc_current_violation = None