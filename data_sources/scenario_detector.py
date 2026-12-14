"""
Scenario Detector
=================

Classifies the current LIORA operating condition from the six-sensor
measurement vector.

Supported scenarios:
    normal
    fault
    stress
    degradation

The detector is independent from the requested synthetic scenario.
That distinction is intentional so synthetic scenario labels can later
be compared against detected labels during evaluation.
"""

import logging
from collections import deque
from typing import Dict, Any, List

logger = logging.getLogger(__name__)


class ScenarioDetector:
    """
    Sensor-based operating-condition detector.

    Detection is based only on measured/derived operating variables.
    It does NOT read the requested synthetic scenario label.

    Sensors
    -------
    T_m   : internal temperature (deg C)
    T_amb : ambient temperature (deg C)
    H     : relative humidity (%)
    I_p   : Peltier current (A)
    V     : vibration (m/s^2)
    D     : door state (0 closed, 1 open)
    """

    def __init__(self, config: dict):
        """Initialize detector thresholds and trend history."""

        self.config = config

        control_cfg = config.get("control", {})

        self.target_temp = float(
            control_cfg.get("target_temperature_c", 4.0)
        )

        self.max_current = float(
            control_cfg.get("max_current_a", 5.0)
        )

        # -----------------------------------------------------
        # Detection thresholds
        # -----------------------------------------------------

        self.thresholds = {
            # Fault indicators
            "fault_temp_offset": 2.0,
            "fault_humidity": 70.0,
            "rapid_temp_rise": 0.20,

            # Stress indicators
            "stress_vibration": 0.50,
            "stress_current": 3.50,
            "stress_temp_offset": 2.0,
            "rapid_temp_change": 0.10,

            # Degradation indicators
            "degradation_vibration": 0.20,
            "vibration_trend": 0.01,
            "degradation_current": 2.20,
            "degradation_temp_error": 0.75,

            # Decision thresholds
            "fault_score_required": 4.0,
            "stress_score_required": 3.0,
            "degradation_score_required": 3.0,
        }

        # -----------------------------------------------------
        # Previous samples
        # -----------------------------------------------------

        self.previous_temp = None
        self.previous_vibration = None

        self.temp_trend = 0.0
        self.vibration_trend = 0.0

        # Short windows improve robustness against one noisy sample.
        self.temp_history = deque(maxlen=10)
        self.vibration_history = deque(maxlen=10)
        self.current_history = deque(maxlen=10)

        logger.info("ScenarioDetector initialized")

    # =========================================================
    # HELPERS
    # =========================================================

    @staticmethod
    def _safe_float(value, default: float = 0.0) -> float:
        """Convert sensor value safely to float."""

        try:
            if value is None:
                return default

            return float(value)

        except (TypeError, ValueError):
            return default

    @staticmethod
    def _mean(values) -> float:
        """Return simple mean without external dependencies."""

        if not values:
            return 0.0

        return sum(values) / len(values)

    def _calculate_trends(
        self,
        T_m: float,
        V: float,
        validated_data: Dict[str, Any],
    ):
        """
        Calculate sample-to-sample trends.

        If StreamRouter supplies derivatives, they are used.
        Otherwise the detector derives changes directly from
        consecutive sensor samples.
        """

        derivatives = validated_data.get("derivatives", {}) or {}

        supplied_dT = derivatives.get("dT_dt")
        supplied_dV = derivatives.get("dV_dt")

        # -----------------------------------------------------
        # Temperature trend
        # -----------------------------------------------------

        if supplied_dT is not None:

            dT = self._safe_float(
                supplied_dT,
                0.0,
            )

        elif self.previous_temp is not None:

            dT = T_m - self.previous_temp

        else:

            dT = 0.0

        # -----------------------------------------------------
        # Vibration trend
        # -----------------------------------------------------

        if supplied_dV is not None:

            dV = self._safe_float(
                supplied_dV,
                0.0,
            )

        elif self.previous_vibration is not None:

            dV = V - self.previous_vibration

        else:

            dV = 0.0

        self.temp_trend = dT
        self.vibration_trend = dV

        return dT, dV

    # =========================================================
    # SCORING
    # =========================================================

    def _score_scenarios(
        self,
        validated_data: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Calculate scenario scores and explanatory indicators.
        """

        meas = validated_data.get(
            "measurement_vector",
            {},
        ) or {}

        # -----------------------------------------------------
        # Read six-sensor state
        # -----------------------------------------------------

        T_m = self._safe_float(
            meas.get("T_m"),
            self.target_temp,
        )

        T_amb = self._safe_float(
            meas.get("T_amb"),
            25.0,
        )

        H = self._safe_float(
            meas.get("H"),
            50.0,
        )

        I_p = self._safe_float(
            meas.get("I_p"),
            0.0,
        )

        V = self._safe_float(
            meas.get("V"),
            0.0,
        )

        D = int(
            round(
                self._safe_float(
                    meas.get("D"),
                    0.0,
                )
            )
        )

        # -----------------------------------------------------
        # Derive temporal behaviour
        # -----------------------------------------------------

        dT, dV = self._calculate_trends(
            T_m,
            V,
            validated_data,
        )

        temp_error = T_m - self.target_temp

        # Update history before calculating rolling statistics.
        self.temp_history.append(T_m)
        self.vibration_history.append(V)
        self.current_history.append(I_p)

        mean_vibration = self._mean(
            self.vibration_history
        )

        mean_current = self._mean(
            self.current_history
        )

        # -----------------------------------------------------
        # Scenario scores
        # -----------------------------------------------------

        scores = {
            "normal": 0.0,
            "fault": 0.0,
            "stress": 0.0,
            "degradation": 0.0,
        }

        indicators: Dict[str, List[str]] = {
            "fault": [],
            "stress": [],
            "degradation": [],
        }

        # =====================================================
        # FAULT
        # =====================================================
        #
        # Strong discrete/system-level abnormal conditions.
        #

        if D == 1:

            scores["fault"] += 4.0

            indicators["fault"].append(
                "Door is OPEN"
            )

        if H > self.thresholds["fault_humidity"]:

            scores["fault"] += 1.5

            indicators["fault"].append(
                f"High humidity: {H:.1f}%"
            )

        if temp_error > self.thresholds["fault_temp_offset"]:

            scores["fault"] += 1.5

            indicators["fault"].append(
                f"Internal temperature above target "
                f"by {temp_error:.2f} °C"
            )

        if dT > self.thresholds["rapid_temp_rise"]:

            scores["fault"] += 1.5

            indicators["fault"].append(
                f"Rapid temperature rise: "
                f"{dT:.3f} °C/sample"
            )

        # =====================================================
        # STRESS
        # =====================================================
        #
        # High dynamic thermal/electrical/mechanical loading.
        #

        if V >= self.thresholds["stress_vibration"]:

            scores["stress"] += 3.0

            indicators["stress"].append(
                f"High vibration: {V:.3f} m/s²"
            )

        if I_p >= self.thresholds["stress_current"]:

            scores["stress"] += 2.0

            indicators["stress"].append(
                f"High current draw: {I_p:.2f} A"
            )

        if abs(temp_error) >= self.thresholds["stress_temp_offset"]:

            scores["stress"] += 1.5

            indicators["stress"].append(
                f"Large thermal deviation: "
                f"{temp_error:+.2f} °C"
            )

        if abs(dT) >= self.thresholds["rapid_temp_change"]:

            scores["stress"] += 1.0

            indicators["stress"].append(
                f"Rapid thermal change: "
                f"{dT:+.3f} °C/sample"
            )

        # Very dry or highly humid operation is an
        # environmental stressor.
        if H < 30.0 or H > 70.0:

            scores["stress"] += 0.5

            indicators["stress"].append(
                f"Humidity stress: {H:.1f}%"
            )

        # =====================================================
        # DEGRADATION
        # =====================================================
        #
        # Persistent/subtle efficiency and vibration deterioration.
        #

        if mean_vibration >= self.thresholds[
            "degradation_vibration"
        ]:

            scores["degradation"] += 1.0

            indicators["degradation"].append(
                f"Elevated rolling vibration: "
                f"{mean_vibration:.3f} m/s²"
            )

        if dV > self.thresholds["vibration_trend"]:

            scores["degradation"] += 1.5

            indicators["degradation"].append(
                f"Vibration increasing: "
                f"{dV:.4f} m/s²/sample"
            )

        if mean_current >= self.thresholds[
            "degradation_current"
        ]:

            scores["degradation"] += 1.0

            indicators["degradation"].append(
                f"Elevated rolling current: "
                f"{mean_current:.2f} A"
            )

        # Efficiency-loss indicator:
        # significant current consumption while temperature
        # remains away from target.
        if (
            mean_current
            >= self.thresholds["degradation_current"]
            and abs(temp_error)
            >= self.thresholds["degradation_temp_error"]
        ):

            scores["degradation"] += 1.0

            indicators["degradation"].append(
                "Cooling effort elevated while "
                "temperature remains away from setpoint"
            )

        # -----------------------------------------------------
        # Update previous samples
        # -----------------------------------------------------

        self.previous_temp = T_m
        self.previous_vibration = V

        return {
            "scores": scores,
            "indicators": indicators,
            "sensor_summary": {
                "T_m": T_m,
                "T_amb": T_amb,
                "H": H,
                "I_p": I_p,
                "V": V,
                "D": D,
                "temp_error": temp_error,
                "dT_dt": dT,
                "dV_dt": dV,
                "mean_vibration": mean_vibration,
                "mean_current": mean_current,
            },
        }

    # =========================================================
    # DECISION
    # =========================================================

    def _select_scenario(
        self,
        scores: Dict[str, float],
    ) -> str:
        """
        Select the scenario using explicit evidence thresholds.

        Normal is no longer given an artificial score of 5.
        """

        fault = scores["fault"]
        stress = scores["stress"]
        degradation = scores["degradation"]

        # -----------------------------------------------------
        # Strong fault evidence has highest safety priority.
        # -----------------------------------------------------

        if (
            fault
            >= self.thresholds["fault_score_required"]
            and fault >= stress
        ):

            return "fault"

        # -----------------------------------------------------
        # Dynamic stress
        # -----------------------------------------------------

        if (
            stress
            >= self.thresholds["stress_score_required"]
            and stress >= degradation
        ):

            return "stress"

        # -----------------------------------------------------
        # Persistent degradation
        # -----------------------------------------------------

        if (
            degradation
            >= self.thresholds[
                "degradation_score_required"
            ]
        ):

            return "degradation"

        return "normal"

    # =========================================================
    # PUBLIC API
    # =========================================================

    def detect(
        self,
        validated_data: Dict[str, Any],
    ) -> str:
        """
        Detect current operating scenario.

        Returns
        -------
        str
            normal, fault, stress, or degradation
        """

        result = self._score_scenarios(
            validated_data
        )

        scores = result["scores"]

        detected = self._select_scenario(
            scores
        )

        logger.debug(
            "Scenario scores: %s -> Detected: %s",
            scores,
            detected,
        )

        return detected

    def detect_and_explain(
        self,
        validated_data: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Detect scenario and return diagnostic evidence.

        Important:
        This method performs scoring once. It does not call detect()
        afterward, preventing trend state from being updated twice
        for the same sensor sample.
        """

        result = self._score_scenarios(
            validated_data
        )

        scores = result["scores"]

        scenario = self._select_scenario(
            scores
        )

        selected_indicators = (
            result["indicators"].get(
                scenario,
                [],
            )
            if scenario != "normal"
            else []
        )

        # -----------------------------------------------------
        # Simple normalized confidence
        # -----------------------------------------------------

        abnormal_scores = [
            scores["fault"],
            scores["stress"],
            scores["degradation"],
        ]

        highest = max(
            abnormal_scores
        )

        if scenario == "normal":

            confidence = max(
                0.0,
                min(
                    1.0,
                    1.0 - highest / 6.0,
                ),
            )

        else:

            total = sum(
                abnormal_scores
            )

            confidence = (
                scores[scenario] / total
                if total > 0
                else 0.0
            )

        logger.debug(
            "Scenario scores: %s -> "
            "Detected: %s, confidence=%.3f",
            scores,
            scenario,
            confidence,
        )

        return {
            "scenario": scenario,
            "confidence": confidence,
            "scores": scores,
            "indicators": selected_indicators,
            "all_indicators": result["indicators"],
            "sensor_summary": result[
                "sensor_summary"
            ],
        }

    # =========================================================
    # RESET
    # =========================================================

    def reset(self):
        """Reset detector state and history."""

        self.previous_temp = None
        self.previous_vibration = None

        self.vibration_trend = 0.0
        self.temp_trend = 0.0

        self.temp_history.clear()
        self.vibration_history.clear()
        self.current_history.clear()

        logger.info(
            "ScenarioDetector reset"
        )