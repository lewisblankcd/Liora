"""
LIORA System Orchestrator
=========================

Autonomous end-to-end cold-storage predictive-maintenance and
maintenance-aware control pipeline.

Pipeline:
    Data Source
        -> Stream Router
        -> Scenario Detection
        -> Feature Engineering
        -> SRG Degradation / RUL Prediction
        -> Hybrid SRG + Non-Convex Control
        -> Persistent Experimental Telemetry

Research outputs are automatically stored in:

    results/<scenario>_<timestamp>/

Each experiment contains:
    sensor_data.csv
    predictions.csv
    control_data.csv
    telemetry.csv
    telemetry.jsonl
    run_summary.json
"""

import csv
import json
import logging
import time

from datetime import datetime
from pathlib import Path
from typing import Dict, Any


# ============================================================
# LIORA COMPONENT IMPORTS
# ============================================================

from data_sources.synthetic.data_generator import SyntheticDataGenerator
from data_sources.stream_router import StreamRouter
from data_sources.scenario_detector import ScenarioDetector
from feature_engineering.feature_fusion import FeatureFusion
from models.hybrid_optimizer.hybrid_controller import HybridController
from models.rul_predictor import RULPredictor
from models.system_model import ColdStorageStateModel


logger = logging.getLogger(__name__)


# ============================================================
# MAIN ORCHESTRATOR
# ============================================================

class LIORAOrchestrator:
    """
    Main LIORA autonomous system orchestrator.

    Pipeline
    --------
    1. Data Source
    2. Stream Router
    3. Scenario Detector
    4. Feature Engineering
    5. SRG degradation / RUL prediction
    6. Hybrid SRG + non-convex control
    7. Persistent research telemetry
    """

    def __init__(
        self,
        config_path: str = "config.json",
        use_synthetic: bool = True,
        scenario: str = "normal",
    ):
        """
        Initialize complete LIORA system.

        Parameters
        ----------
        config_path:
            Path to configuration JSON.

        use_synthetic:
            True  -> synthetic experiment
            False -> real sensor acquisition.

        scenario:
            Synthetic scenario:
                normal
                fault
                stress
                degradation
                auto
        """

        logger.info("=" * 70)
        logger.info("INITIALIZING LIORA ORCHESTRATOR")
        logger.info("=" * 70)

        # ----------------------------------------------------
        # Load configuration
        # ----------------------------------------------------

        with open(config_path, "r", encoding="utf-8") as f:
            self.config = json.load(f)

        self.use_synthetic = use_synthetic

        # "auto" defaults generator to normal while scenario detector
        # remains capable of identifying changing conditions.
        self.scenario = "normal" if scenario == "auto" else scenario

        self._control_step = 0
        self._data_buffer = []
        self._telemetry_history = []

        # Experiment-output state
        self._run_dir = None
        self._run_paths = {}
        self._run_start_datetime = None
        self._failed_cycles = 0

        # ----------------------------------------------------
        # Initialize pipeline
        # ----------------------------------------------------

        logger.info("\n[1/7] Initializing Data Source...")
        self._init_data_source()

        logger.info("[2/7] Initializing Stream Router...")
        self.stream_router = StreamRouter(self.config)

        logger.info("[3/7] Initializing Scenario Detector...")
        self.scenario_detector = ScenarioDetector(self.config)

        logger.info("[4/7] Initializing Feature Engineer...")
        self.feature_fusion = FeatureFusion(self.config)

        logger.info("[5/7] Initializing Hybrid Controller...")
        self.hybrid_controller = HybridController(self.config)

        logger.info("[6/7] Initializing RUL Predictor...")
        self.rul_predictor = RULPredictor(self.config)

        logger.info("[7/7] Initializing System Model...")
        self.system_model = ColdStorageStateModel(self.config)

        logger.info("=" * 70)
        logger.info("[OK] LIORA ORCHESTRATOR READY")
        logger.info("=" * 70)

    # ========================================================
    # DATA SOURCE
    # ========================================================

    def _init_data_source(self):
        """Initialize synthetic generator or physical sensors."""

        if self.use_synthetic:

            logger.info("  -> Using SYNTHETIC data generator")

            self.data_source = SyntheticDataGenerator(
                self.config,
                scenario=self.scenario,
                degradation_rate={
                    # Nominal degradation
                    "normal": 3.2e-9,

                    # Accelerated software-in-the-loop conditions
                    "fault": 2.0e-7,
                    "stress": 8.0e-8,
                    "degradation": 3.0e-7,
                }.get(self.scenario, 3.2e-9),
            )

            self.data_source_type = "synthetic"

        else:

            logger.info("  -> Using REAL sensors (Raspberry Pi)")

            from data_sources.edge.sensor_manager import SensorManager

            self.data_source = SensorManager(self.config)

            self.data_source_type = "real"

    # ========================================================
    # EXPERIMENT OUTPUT INITIALIZATION
    # ========================================================

    def _prepare_experiment_output(self):
        """
        Create a unique output directory for the current experiment.

        Nothing is overwritten between runs.
        """

        timestamp = datetime.now().strftime("%Y-%m-%d_%H%M%S_%f")

        self._run_dir = (
            Path("results")
            / f"{self.scenario}_{timestamp}"
        )

        self._run_dir.mkdir(parents=True, exist_ok=True)

        self._run_start_datetime = datetime.now()

        self._run_paths = {
            "sensors": self._run_dir / "sensor_data.csv",
            "predictions": self._run_dir / "predictions.csv",
            "control": self._run_dir / "control_data.csv",
            "telemetry": self._run_dir / "telemetry.csv",
            "jsonl": self._run_dir / "telemetry.jsonl",
            "summary": self._run_dir / "run_summary.json",
        }

        # ----------------------------------------------------
        # Sensor CSV
        # ----------------------------------------------------

        sensor_fields = [
            "timestamp",
            "cycle",
            "requested_scenario",
            "detected_scenario",
            "T_m",
            "T_amb",
            "H",
            "I_p",
            "V",
            "D",
            "valid",
            "anomaly_count",
        ]

        self._write_csv_header(
            self._run_paths["sensors"],
            sensor_fields,
        )

        # ----------------------------------------------------
        # Prediction CSV
        # ----------------------------------------------------

        prediction_fields = [
            "timestamp",
            "cycle",
            "requested_scenario",
            "detected_scenario",
            "health_index",
            "observed_health",
            "status",
            "rul_hours",
            "degradation_rate",
            "srg_backend",
        ]

        self._write_csv_header(
            self._run_paths["predictions"],
            prediction_fields,
        )

        # ----------------------------------------------------
        # Control CSV
        # ----------------------------------------------------

        control_fields = [
            "timestamp",
            "cycle",
            "requested_scenario",
            "detected_scenario",
            "pwm",
            "control_mode",
            "srg_output",
            "nc_output",
            "hybrid_control",
            "srg_only_control",
            "srg_weight",
            "nc_weight",
            "blend_cycle",
            "nc_backend",
            "nc_initial_cost",
            "nc_final_cost",
            "nc_improvement",
            "nc_improvement_percent",
            "nc_predicted_temperature",
            "nc_predicted_current",
            "nc_temperature_violation",
            "nc_current_violation",
        ]

        self._write_csv_header(
            self._run_paths["control"],
            control_fields,
        )

        # ----------------------------------------------------
        # Comprehensive synchronized CSV
        # ----------------------------------------------------

        telemetry_fields = [
            "timestamp",
            "cycle",
            "duration_ms",

            "requested_scenario",
            "detected_scenario",

            "T_m",
            "T_amb",
            "H",
            "I_p",
            "V",
            "D",

            "health_index",
            "observed_health",
            "status",
            "rul_hours",
            "degradation_rate",
            "srg_backend",

            "pwm",
            "control_mode",
            "srg_output",
            "nc_output",
            "hybrid_control",
            "srg_only_control",
            "srg_weight",
            "nc_weight",
            "blend_cycle",
            "nc_backend",
            "nc_initial_cost",
            "nc_final_cost",
            "nc_improvement",
            "nc_improvement_percent",
            "nc_predicted_temperature",
            "nc_predicted_current",
            "nc_temperature_violation",
            "nc_current_violation",

            "valid",
            "anomaly_count",

            "scenario_indicators",
            "anomalies",
            "warnings",
            "features",
        ]

        self._write_csv_header(
            self._run_paths["telemetry"],
            telemetry_fields,
        )

        logger.info(
            f"Experiment output directory: "
            f"{self._run_dir.resolve()}"
        )

    @staticmethod
    def _write_csv_header(path: Path, fieldnames: list):
        """Create CSV and write its header."""

        with open(
            path,
            "w",
            newline="",
            encoding="utf-8",
        ) as f:

            writer = csv.DictWriter(
                f,
                fieldnames=fieldnames,
            )

            writer.writeheader()

    @staticmethod
    def _append_csv(path: Path, row: Dict[str, Any]):
        """Append one synchronized observation to a CSV."""

        # Use the field order already written in the CSV header.  Building
        # fieldnames from row.keys() can silently place values under the
        # wrong columns whenever a row dictionary uses a different order.
        with open(
            path,
            "r",
            newline="",
            encoding="utf-8",
        ) as f:

            reader = csv.reader(f)
            fieldnames = next(reader)

        with open(
            path,
            "a",
            newline="",
            encoding="utf-8",
        ) as f:

            writer = csv.DictWriter(
                f,
                fieldnames=fieldnames,
                extrasaction="ignore",
            )

            writer.writerow(row)

    # ========================================================
    # SINGLE CONTROL CYCLE
    # ========================================================

    def run_control_cycle(self) -> Dict[str, Any]:
        """
        Execute one complete LIORA control cycle.

        Intended nominal sampling rate:
            10 Hz
            100 ms per cycle
        """

        self._control_step += 1

        cycle_start = time.time()

        # ====================================================
        # STEP 1: DATA SOURCE
        # ====================================================

        if self.use_synthetic:

            raw_data = self.data_source.generate()

        else:

            raw_data = self.data_source.read_all_sensors()

        # Normalize real-sensor payload if necessary
        if (
            not self.use_synthetic
            and "measurement_vector" not in raw_data
        ):

            raw_data = {
                "timestamp": datetime.now().isoformat(),
                "scenario": "real",
                "measurement_vector": raw_data,
            }

        # ====================================================
        # STEP 2: STREAM ROUTER
        # ====================================================

        validated_data = self.stream_router.process(raw_data)

        # ====================================================
        # STEP 3: SCENARIO DETECTION
        # ====================================================

        scenario_info = (
            self.scenario_detector.detect_and_explain(
                validated_data
            )
        )

        # ====================================================
        # STEP 4: FEATURE ENGINEERING
        # ====================================================

        features_output = (
            self.feature_fusion.extract_features(
                validated_data["measurement_vector"]
            )
        )

        # ====================================================
        # STEP 5: SRG DEGRADATION / RUL
        # ====================================================

        # Synthetic health is allowed as observable
        # experimental ground truth.
        #
        # Real-sensor mode does NOT fabricate health labels.

        observed_health = None

        if isinstance(raw_data, dict):

            observed_health = raw_data.get(
                "health_index"
            )

        rul_output = self.rul_predictor.predict(
            validated_data["measurement_vector"],
            features_output,
            observed_health=observed_health,
        )

        # ====================================================
        # STEP 6: HYBRID CONTROL
        # ====================================================

        control_output = (
            self.hybrid_controller.compute_optimal_control(
                features_output,
                measurement_vector=(
                    validated_data["measurement_vector"]
                ),
                maintenance=rul_output,
            )
        )

        pwm_value = control_output["control"]

        # ====================================================
        # STEP 7: COMPILE COMPLETE TELEMETRY
        # ====================================================

        telemetry = {

            "timestamp": validated_data["timestamp"],

            "cycle": self._control_step,

            "duration_ms": (
                time.time() - cycle_start
            ) * 1000,

            # -----------------------------------------------
            # Sensor vector
            # -----------------------------------------------

            "sensors": {

                "T_m": (
                    validated_data[
                        "measurement_vector"
                    ].get("T_m")
                ),

                "H": (
                    validated_data[
                        "measurement_vector"
                    ].get("H")
                ),

                "V": (
                    validated_data[
                        "measurement_vector"
                    ].get("V")
                ),

                "I_p": (
                    validated_data[
                        "measurement_vector"
                    ].get("I_p")
                ),

                "T_amb": (
                    validated_data[
                        "measurement_vector"
                    ].get("T_amb")
                ),

                "D": (
                    validated_data[
                        "measurement_vector"
                    ].get("D")
                ),
            },

            # -----------------------------------------------
            # Scenario information
            # -----------------------------------------------

            "scenario": {

                "requested": self.scenario,

                "detected": (
                    scenario_info["scenario"]
                ),

                "indicators": (
                    scenario_info["indicators"]
                ),
            },

            # -----------------------------------------------
            # Feature-engineering output
            # -----------------------------------------------

            "features": (
                features_output.get(
                    "features",
                    {}
                )
            ),

            # -----------------------------------------------
            # Controller output
            # -----------------------------------------------

            "control": {

                "pwm": pwm_value,

                "mode": control_output.get(
                    "mode"
                ),

                "srg_output": control_output.get(
                    "srg_output"
                ),

                "nc_output": control_output.get(
                    "nc_output"
                ),

                "blend_ratio": control_output.get(
                    "blend_ratio"
                ),

                "hybrid_control": (
                    control_output.get(
                        "hybrid_control"
                    )
                ),

                "srg_only_control": (
                    control_output.get(
                        "srg_only_control"
                    )
                ),

                "blend_cycle": (
                    control_output.get(
                        "blend_cycle",
                        False,
                    )
                ),

                "nc_backend": (
                    control_output.get(
                        "nc_backend"
                    )
                ),

                "controller_cycle_number": (
                    control_output.get(
                        "cycle_number"
                    )
                ),

                "nc_initial_cost": (
                    control_output.get(
                        "nc_initial_cost"
                    )
                ),

                "nc_final_cost": (
                    control_output.get(
                        "nc_final_cost"
                    )
                ),

                "nc_improvement": (
                    control_output.get(
                        "nc_improvement"
                    )
                ),

                "nc_improvement_percent": (
                    control_output.get(
                        "nc_improvement_percent"
                    )
                ),

                "nc_predicted_temperature": (
                    control_output.get(
                        "nc_predicted_temperature"
                    )
                ),

                "nc_predicted_current": (
                    control_output.get(
                        "nc_predicted_current"
                    )
                ),

                "nc_temperature_violation": (
                    control_output.get(
                        "nc_temperature_violation"
                    )
                ),

                "nc_current_violation": (
                    control_output.get(
                        "nc_current_violation"
                    )
                ),
            },

            # -----------------------------------------------
            # Health / degradation / RUL
            # -----------------------------------------------

            "health": {

                "health_index": (
                    rul_output["health_index"]
                ),

                "observed_health": (
                    observed_health
                ),

                "status": (
                    rul_output["status"]
                ),

                "rul_hours": (
                    rul_output["rul_hours"]
                ),

                "degradation_rate": (
                    rul_output["degradation_rate"]
                ),

                # This is intentionally optional because
                # different predictor implementations may
                # expose the backend using different keys.

                "srg_backend": (
                    rul_output.get(
                        "srg_backend",
                        rul_output.get("backend"),
                    )
                ),
            },

            # -----------------------------------------------
            # Validation
            # -----------------------------------------------

            "validation": {

                "valid": (
                    validated_data["valid"]
                ),

                "anomalies": (
                    validated_data["anomalies"]
                ),

                "warnings": (
                    validated_data["warnings"]
                ),
            },
        }

        # Keep in memory for dashboard/API/statistics
        self._telemetry_history.append(
            telemetry
        )

        # Persist immediately if an experiment is active.
        #
        # This prevents loss of the entire experiment if
        # execution is interrupted before completion.

        if self._run_dir is not None:

            self._persist_cycle(
                telemetry
            )

        return telemetry

    # ========================================================
    # PERSIST ONE CYCLE
    # ========================================================

    def _persist_cycle(
        self,
        telemetry: Dict[str, Any],
    ):
        """Persist one complete control cycle."""

        sensors = telemetry["sensors"]
        health = telemetry["health"]
        control = telemetry["control"]
        validation = telemetry["validation"]
        scenario = telemetry["scenario"]

        # Split controller blend ratio into analysis-friendly numeric columns.
        # The controller still keeps its native blend_ratio internally; only
        # the persisted CSV representation is normalized.
        blend_ratio = control.get("blend_ratio")

        if (
            isinstance(blend_ratio, (tuple, list))
            and len(blend_ratio) == 2
        ):
            srg_weight = blend_ratio[0]
            nc_weight = blend_ratio[1]
        else:
            srg_weight = None
            nc_weight = None

        # ----------------------------------------------------
        # Sensor data
        # ----------------------------------------------------

        sensor_row = {

            "timestamp": telemetry["timestamp"],
            "cycle": telemetry["cycle"],

            "requested_scenario": (
                scenario.get("requested")
            ),

            "detected_scenario": (
                scenario.get("detected")
            ),

            "T_m": sensors.get("T_m"),
            "T_amb": sensors.get("T_amb"),
            "H": sensors.get("H"),
            "I_p": sensors.get("I_p"),
            "V": sensors.get("V"),
            "D": sensors.get("D"),

            "valid": validation.get("valid"),

            "anomaly_count": len(
                validation.get(
                    "anomalies",
                    [],
                )
            ),
        }

        self._append_csv(
            self._run_paths["sensors"],
            sensor_row,
        )

        # ----------------------------------------------------
        # Prediction data
        # ----------------------------------------------------

        prediction_row = {

            "timestamp": telemetry["timestamp"],
            "cycle": telemetry["cycle"],

            "requested_scenario": (
                scenario.get("requested")
            ),

            "detected_scenario": (
                scenario.get("detected")
            ),

            "health_index": (
                health.get("health_index")
            ),

            "observed_health": (
                health.get("observed_health")
            ),

            "status": health.get("status"),

            "rul_hours": (
                health.get("rul_hours")
            ),

            "degradation_rate": (
                health.get(
                    "degradation_rate"
                )
            ),

            "srg_backend": (
                health.get("srg_backend")
            ),
        }

        self._append_csv(
            self._run_paths["predictions"],
            prediction_row,
        )

        # ----------------------------------------------------
        # Control data
        # ----------------------------------------------------

        control_row = {

            "timestamp": telemetry["timestamp"],
            "cycle": telemetry["cycle"],

            "requested_scenario": (
                scenario.get("requested")
            ),

            "detected_scenario": (
                scenario.get("detected")
            ),

            "pwm": control.get("pwm"),

            "control_mode": (
                control.get("mode")
            ),

            "srg_output": (
                control.get("srg_output")
            ),

            "nc_output": (
                control.get("nc_output")
            ),

            "hybrid_control": (
                control.get(
                    "hybrid_control"
                )
            ),

            "srg_only_control": (
                control.get(
                    "srg_only_control"
                )
            ),

            "srg_weight": srg_weight,
            "nc_weight": nc_weight,

            "blend_cycle": (
                control.get(
                    "blend_cycle",
                    False,
                )
            ),

            "nc_backend": (
                control.get("nc_backend")
            ),

            "nc_initial_cost": control.get("nc_initial_cost"),
            "nc_final_cost": control.get("nc_final_cost"),
            "nc_improvement": control.get("nc_improvement"),
            "nc_improvement_percent": control.get("nc_improvement_percent"),
            "nc_predicted_temperature": control.get("nc_predicted_temperature"),
            "nc_predicted_current": control.get("nc_predicted_current"),
            "nc_temperature_violation": control.get("nc_temperature_violation"),
            "nc_current_violation": control.get("nc_current_violation"),
        }

        self._append_csv(
            self._run_paths["control"],
            control_row,
        )

        # ----------------------------------------------------
        # Comprehensive synchronized telemetry
        # ----------------------------------------------------

        telemetry_row = {

            "timestamp": telemetry["timestamp"],
            "cycle": telemetry["cycle"],

            "duration_ms": (
                telemetry["duration_ms"]
            ),

            "requested_scenario": (
                scenario.get("requested")
            ),

            "detected_scenario": (
                scenario.get("detected")
            ),

            "T_m": sensors.get("T_m"),
            "T_amb": sensors.get("T_amb"),
            "H": sensors.get("H"),
            "I_p": sensors.get("I_p"),
            "V": sensors.get("V"),
            "D": sensors.get("D"),

            "health_index": (
                health.get("health_index")
            ),

            "observed_health": (
                health.get("observed_health")
            ),

            "status": health.get("status"),

            "rul_hours": (
                health.get("rul_hours")
            ),

            "degradation_rate": (
                health.get(
                    "degradation_rate"
                )
            ),

            "srg_backend": (
                health.get("srg_backend")
            ),

            "pwm": control.get("pwm"),

            "control_mode": (
                control.get("mode")
            ),

            "srg_output": (
                control.get("srg_output")
            ),

            "nc_output": (
                control.get("nc_output")
            ),

            "hybrid_control": (
                control.get(
                    "hybrid_control"
                )
            ),

            "srg_only_control": (
                control.get(
                    "srg_only_control"
                )
            ),

            "srg_weight": srg_weight,
            "nc_weight": nc_weight,

            "blend_cycle": (
                control.get(
                    "blend_cycle",
                    False,
                )
            ),

            "nc_backend": (
                control.get("nc_backend")
            ),

            "nc_initial_cost": control.get("nc_initial_cost"),
            "nc_final_cost": control.get("nc_final_cost"),
            "nc_improvement": control.get("nc_improvement"),
            "nc_improvement_percent": control.get("nc_improvement_percent"),
            "nc_predicted_temperature": control.get("nc_predicted_temperature"),
            "nc_predicted_current": control.get("nc_predicted_current"),
            "nc_temperature_violation": control.get("nc_temperature_violation"),
            "nc_current_violation": control.get("nc_current_violation"),

            "valid": validation.get("valid"),

            "anomaly_count": len(
                validation.get(
                    "anomalies",
                    [],
                )
            ),

            "scenario_indicators": json.dumps(
                scenario.get(
                    "indicators",
                    {}
                ),
                default=str,
            ),

            "anomalies": json.dumps(
                validation.get(
                    "anomalies",
                    []
                ),
                default=str,
            ),

            "warnings": json.dumps(
                validation.get(
                    "warnings",
                    []
                ),
                default=str,
            ),

            "features": json.dumps(
                telemetry.get(
                    "features",
                    {}
                ),
                default=str,
            ),
        }

        self._append_csv(
            self._run_paths["telemetry"],
            telemetry_row,
        )

        # ----------------------------------------------------
        # Full JSONL telemetry
        # ----------------------------------------------------

        with open(
            self._run_paths["jsonl"],
            "a",
            encoding="utf-8",
        ) as f:

            f.write(
                json.dumps(
                    telemetry,
                    default=str,
                )
                + "\n"
            )

    # ========================================================
    # AUTONOMOUS RUN
    # ========================================================

    def run_autonomous(
        self,
        num_cycles: int = 100,
        log_interval: int = 10,
    ):
        """
        Run autonomous LIORA experiment.

        Experimental data are automatically persisted
        during execution.
        """

        # New run = new experiment directory
        self._prepare_experiment_output()

        logger.info("\n" + "=" * 70)

        logger.info(
            f"STARTING AUTONOMOUS RUN: "
            f"{num_cycles} cycles @ 10 Hz"
        )

        logger.info(
            f"Scenario: {self.scenario}"
        )

        logger.info(
            f"Data source: "
            f"{self.data_source_type}"
        )

        logger.info(
            f"Results directory: "
            f"{self._run_dir.resolve()}"
        )

        logger.info("=" * 70 + "\n")

        start_time = time.time()

        self._failed_cycles = 0

        for cycle in range(num_cycles):

            try:

                # --------------------------------------------
                # Execute complete cycle
                # --------------------------------------------

                telemetry = (
                    self.run_control_cycle()
                )

                # --------------------------------------------
                # Console summary
                # --------------------------------------------

                if (
                    (cycle + 1)
                    % log_interval
                    == 0
                ):

                    self._log_cycle_summary(
                        telemetry
                    )

                # --------------------------------------------
                # Maintain nominal 10 Hz schedule
                # --------------------------------------------

                elapsed = (
                    time.time()
                    - start_time
                )

                expected_time = (
                    cycle + 1
                ) * 0.1

                sleep_time = max(
                    0,
                    expected_time - elapsed,
                )

                if sleep_time > 0:

                    time.sleep(
                        sleep_time
                    )

            except Exception as e:

                self._failed_cycles += 1

                logger.error(
                    f"Error in control cycle "
                    f"{cycle + 1}: {e}",
                    exc_info=True,
                )

                continue

        total_time = (
            time.time() - start_time
        )

        # ----------------------------------------------------
        # Final console summary
        # ----------------------------------------------------

        self._log_final_summary(
            num_cycles,
            total_time,
        )

        # ----------------------------------------------------
        # Persistent experiment summary
        # ----------------------------------------------------

        self._save_run_summary(
            requested_cycles=num_cycles,
            total_time=total_time,
        )

        logger.info(
            f"Experiment results saved to: "
            f"{self._run_dir.resolve()}"
        )

        logger.info(
            "Files created:"
        )

        for name, path in (
            self._run_paths.items()
        ):

            logger.info(
                f"  {name}: "
                f"{path.resolve()}"
            )

        # Return output folder so other code can use it.
        return str(
            self._run_dir
        )

    # ========================================================
    # SAVE RUN SUMMARY
    # ========================================================

    def _save_run_summary(
        self,
        requested_cycles: int,
        total_time: float,
    ):
        """Write experiment-level metadata and final results."""

        successful_cycles = len(
            self._telemetry_history
        )

        average_cycle_ms = (
            total_time
            / requested_cycles
            * 1000
            if requested_cycles > 0
            else 0.0
        )

        summary = {

            "experiment": {
                "scenario": self.scenario,
                "data_source": (
                    self.data_source_type
                ),
                "start_time": (
                    self._run_start_datetime.isoformat()
                    if self._run_start_datetime
                    else None
                ),
                "end_time": (
                    datetime.now().isoformat()
                ),
                "results_directory": (
                    str(
                        self._run_dir.resolve()
                    )
                ),
            },

            "execution": {
                "requested_cycles": (
                    requested_cycles
                ),
                "successful_cycles": (
                    successful_cycles
                ),
                "failed_cycles": (
                    self._failed_cycles
                ),
                "total_time_seconds": (
                    total_time
                ),
                "average_cycle_time_ms": (
                    average_cycle_ms
                ),
                "nominal_sampling_rate_hz": 10.0,
            },

            "final_state": None,

            "files": {
                name: str(
                    path.resolve()
                )
                for name, path
                in self._run_paths.items()
                if name != "summary"
            },
        }

        if self._telemetry_history:

            latest = (
                self._telemetry_history[-1]
            )

            summary["final_state"] = {

                "cycle": (
                    latest["cycle"]
                ),

                "detected_scenario": (
                    latest[
                        "scenario"
                    ].get("detected")
                ),

                "health_index": (
                    latest[
                        "health"
                    ].get("health_index")
                ),

                "observed_health": (
                    latest[
                        "health"
                    ].get(
                        "observed_health"
                    )
                ),

                "status": (
                    latest[
                        "health"
                    ].get("status")
                ),

                "rul_hours": (
                    latest[
                        "health"
                    ].get("rul_hours")
                ),

                "degradation_rate": (
                    latest[
                        "health"
                    ].get(
                        "degradation_rate"
                    )
                ),

                "pwm": (
                    latest[
                        "control"
                    ].get("pwm")
                ),

                "control_mode": (
                    latest[
                        "control"
                    ].get("mode")
                ),

                "srg_backend": (
                    latest[
                        "health"
                    ].get("srg_backend")
                ),

                "nc_backend": (
                    latest[
                        "control"
                    ].get("nc_backend")
                ),
            }

        with open(
            self._run_paths["summary"],
            "w",
            encoding="utf-8",
        ) as f:

            json.dump(
                summary,
                f,
                indent=2,
                default=str,
            )

    # ========================================================
    # CONSOLE LOGGING
    # ========================================================

    def _log_cycle_summary(
        self,
        telemetry: Dict[str, Any],
    ):
        """Log compact cycle summary."""

        cycle = telemetry["cycle"]

        scenario = (
            telemetry[
                "scenario"
            ]["detected"]
        )

        T_m = (
            telemetry[
                "sensors"
            ]["T_m"]
        )

        H = (
            telemetry[
                "sensors"
            ]["H"]
        )

        V = (
            telemetry[
                "sensors"
            ]["V"]
        )

        pwm = (
            telemetry[
                "control"
            ]["pwm"]
        )

        health = (
            telemetry[
                "health"
            ]["health_index"]
        )

        status = (
            telemetry[
                "health"
            ]["status"]
        )

        logger.info(

            f"[Cycle {cycle:5d}] "

            f"Scenario: "
            f"{scenario:12s} | "

            f"T_m: "
            f"{T_m:6.2f}°C | "

            f"H: "
            f"{H:5.1f}% | "

            f"V: "
            f"{V:6.3f} m/s² | "

            f"PWM: "
            f"{pwm:.3f} | "

            f"Health: "
            f"{health:.2f} "
            f"({status})"
        )

    def _log_final_summary(
        self,
        num_cycles: int,
        total_time: float,
    ):
        """Log final autonomous-run summary."""

        logger.info(
            "\n" + "=" * 70
        )

        logger.info(
            "AUTONOMOUS RUN COMPLETE"
        )

        logger.info(
            "=" * 70
        )

        logger.info(
            f"Cycles requested: "
            f"{num_cycles}"
        )

        logger.info(
            f"Cycles completed: "
            f"{len(self._telemetry_history)}"
        )

        logger.info(
            f"Cycles failed: "
            f"{self._failed_cycles}"
        )

        logger.info(
            f"Total time: "
            f"{total_time:.2f} seconds"
        )

        if num_cycles > 0:

            logger.info(
                f"Average cycle time: "
                f"{total_time / num_cycles * 1000:.2f} ms"
            )

        if self._telemetry_history:

            latest = (
                self._telemetry_history[-1]
            )

            logger.info(
                "\nFinal Health Status:"
            )

            logger.info(
                f"  Health Index: "
                f"{latest['health']['health_index']:.3f}"
            )

            logger.info(
                f"  Status: "
                f"{latest['health']['status']}"
            )

            logger.info(
                f"  RUL: "
                f"{latest['health']['rul_hours']:.2f} hours"
            )

            logger.info(
                f"  Degradation Rate: "
                f"{latest['health']['degradation_rate']}"
            )

    # ========================================================
    # TELEMETRY ACCESS
    # ========================================================

    def get_telemetry_history(self) -> list:
        """Return in-memory telemetry history."""

        return self._telemetry_history

    # ========================================================
    # MANUAL CSV EXPORT
    # ========================================================

    def save_telemetry_to_csv(
        self,
        output_path: str = "telemetry.csv",
    ):
        """
        Export current in-memory telemetry history manually.

        This remains available for compatibility with
        existing scripts, although run_autonomous() now
        saves experimental data automatically.
        """

        if not self._telemetry_history:

            logger.warning(
                "No telemetry data to save"
            )

            return

        rows = []

        for t in self._telemetry_history:

            blend_ratio = t["control"].get("blend_ratio")

            if (
                isinstance(blend_ratio, (tuple, list))
                and len(blend_ratio) == 2
            ):
                srg_weight = blend_ratio[0]
                nc_weight = blend_ratio[1]
            else:
                srg_weight = None
                nc_weight = None

            row = {

                "timestamp": t["timestamp"],

                "cycle": t["cycle"],

                "duration_ms": (
                    t.get("duration_ms")
                ),

                # --------------------------------------------
                # Sensors
                # --------------------------------------------

                "T_m": (
                    t["sensors"].get("T_m")
                ),

                "T_amb": (
                    t["sensors"].get("T_amb")
                ),

                "H": (
                    t["sensors"].get("H")
                ),

                "I_p": (
                    t["sensors"].get("I_p")
                ),

                "V": (
                    t["sensors"].get("V")
                ),

                "D": (
                    t["sensors"].get("D")
                ),

                # --------------------------------------------
                # Scenario
                # --------------------------------------------

                "requested_scenario": (
                    t["scenario"].get(
                        "requested"
                    )
                ),

                "detected_scenario": (
                    t["scenario"].get(
                        "detected"
                    )
                ),

                # --------------------------------------------
                # Control
                # --------------------------------------------

                "pwm": (
                    t["control"].get("pwm")
                ),

                "control_mode": (
                    t["control"].get(
                        "mode"
                    )
                ),

                "srg_output": (
                    t["control"].get(
                        "srg_output"
                    )
                ),

                "nc_output": (
                    t["control"].get(
                        "nc_output"
                    )
                ),

                "hybrid_control": (
                    t["control"].get(
                        "hybrid_control"
                    )
                ),

                "srg_only_control": (
                    t["control"].get(
                        "srg_only_control"
                    )
                ),

                "srg_weight": srg_weight,
                "nc_weight": nc_weight,

                "blend_cycle": (
                    t["control"].get(
                        "blend_cycle",
                        False,
                    )
                ),

                "nc_backend": (
                    t["control"].get(
                        "nc_backend"
                    )
                ),

                "nc_initial_cost": t["control"].get("nc_initial_cost"),
                "nc_final_cost": t["control"].get("nc_final_cost"),
                "nc_improvement": t["control"].get("nc_improvement"),
                "nc_improvement_percent": t["control"].get("nc_improvement_percent"),
                "nc_predicted_temperature": t["control"].get("nc_predicted_temperature"),
                "nc_predicted_current": t["control"].get("nc_predicted_current"),
                "nc_temperature_violation": t["control"].get("nc_temperature_violation"),
                "nc_current_violation": t["control"].get("nc_current_violation"),

                # --------------------------------------------
                # Prediction / health
                # --------------------------------------------

                "health_index": (
                    t["health"].get(
                        "health_index"
                    )
                ),

                "observed_health": (
                    t["health"].get(
                        "observed_health"
                    )
                ),

                "status": (
                    t["health"].get(
                        "status"
                    )
                ),

                "rul_hours": (
                    t["health"].get(
                        "rul_hours"
                    )
                ),

                "degradation_rate": (
                    t["health"].get(
                        "degradation_rate"
                    )
                ),

                "srg_backend": (
                    t["health"].get(
                        "srg_backend"
                    )
                ),

                # --------------------------------------------
                # Validation
                # --------------------------------------------

                "valid": (
                    t["validation"].get(
                        "valid"
                    )
                ),

                "anomaly_count": len(
                    t["validation"].get(
                        "anomalies",
                        [],
                    )
                ),
            }

            rows.append(row)

        output_path = Path(
            output_path
        )

        output_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        fieldnames = list(
            rows[0].keys()
        )

        with open(
            output_path,
            "w",
            newline="",
            encoding="utf-8",
        ) as f:

            writer = csv.DictWriter(
                f,
                fieldnames=fieldnames,
            )

            writer.writeheader()

            writer.writerows(
                rows
            )

        logger.info(
            f"Telemetry saved to "
            f"{output_path.resolve()}"
        )

    # ========================================================
    # RESET
    # ========================================================

    def reset(self):
        """Reset LIORA system state."""

        logger.info(
            "Resetting LIORA system..."
        )

        self._control_step = 0
        self._data_buffer = []
        self._telemetry_history = []

        self._run_dir = None
        self._run_paths = {}
        self._run_start_datetime = None
        self._failed_cycles = 0

        self.data_source.reset()
        self.stream_router.reset()
        self.scenario_detector.reset()
        self.feature_fusion.reset()
        self.hybrid_controller.reset()
        self.rul_predictor.reset()

        logger.info(
            "System reset complete"
        )
