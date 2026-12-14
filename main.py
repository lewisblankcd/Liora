#!/usr/bin/env python3
"""
LIORA - Smart Cold Storage Temperature Control System
Entry point (CLI + system bootstrap)
"""

import sys
import json
import asyncio
import logging
from pathlib import Path
from argparse import ArgumentParser

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/system.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

from data_sources.edge.sensor_manager import SensorManager
from data_sources.stream_router import StreamRouter
from feature_engineering.feature_fusion import FeatureFusion
from models.hybrid_optimizer.hybrid_controller import HybridController
from control.peltier_controller import PeltierController
from dashboard.api.main import start_dashboard


class LIORASystem:
    """Main system controller"""

    def __init__(self, config_path: str = 'config.json'):
        self.config = self._load_config(config_path)
        self.sensor_manager = SensorManager(self.config)
        self.stream_router = StreamRouter(self.config)
        self.feature_fusion = FeatureFusion(self.config)
        self.optimizer = HybridController(self.config)
        self.peltier = PeltierController(self.config)
        logger.info("LIORA System initialized")

    @staticmethod
    def _load_config(config_path: str) -> dict:
        """Load system configuration"""
        try:
            with open(config_path, 'r') as f:
                config = json.load(f)
            logger.info(f"Configuration loaded from {config_path}")
            return config
        except FileNotFoundError:
            logger.error(f"Configuration file {config_path} not found")
            sys.exit(1)

    async def run_control_loop(self):
        """Main control loop - reads sensors, optimizes, controls Peltier"""
        logger.info("Starting control loop...")

        try:
            while True:
                # Read sensor data
                sensor_data = self.sensor_manager.read_all_sensors()
                logger.debug(f"Sensor data: {sensor_data}")

                # Route through stream validation
                validated_data = self.stream_router.process(sensor_data)

                # Extract features from measurement vector
                features_output = self.feature_fusion.extract_features(
                    validated_data['measurement_vector']
                )

                # Optimize control signal
                control_result = self.optimizer.compute_optimal_control(features_output, measurement_vector=validated_data['measurement_vector'])
                logger.debug(f"Control result: {control_result}")

                # Extract the actual control value (should be float [0,1])
                control_signal = control_result.get('control', 0.0) if isinstance(control_result,
                                                                                  dict) else control_result

                # Apply to Peltier module
                self.peltier.apply_control(control_signal)

                # Small delay before next iteration
                await asyncio.sleep(0.1)

        except KeyboardInterrupt:
            logger.info("Control loop interrupted by user")
        except Exception as e:
            logger.error(f"Error in control loop: {e}", exc_info=True)
        finally:
            self.cleanup()

    def cleanup(self):
        """Clean shutdown"""
        logger.info("Shutting down LIORA system...")
        self.peltier.safe_shutdown()
        self.sensor_manager.close()

    async def start_dashboard(self, port: int = 8000):
        """Start REST API dashboard"""
        logger.info(f"Starting dashboard on port {port}...")
        await start_dashboard(port, self.sensor_manager, self.optimizer)


def main():
    parser = ArgumentParser(description='LIORA Smart Cold Storage Control System')
    parser.add_argument('--config', default='config.json', help='Configuration file path')
    parser.add_argument('--mode', choices=['control', 'dashboard', 'both'],
                        default='both', help='Operation mode')
    parser.add_argument('--port', type=int, default=8000, help='Dashboard port')

    args = parser.parse_args()

    system = LIORASystem(args.config)

    if args.mode == 'control':
        asyncio.run(system.run_control_loop())
    elif args.mode == 'dashboard':
        asyncio.run(system.start_dashboard(args.port))
    else:  # both
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

        control_task = loop.create_task(system.run_control_loop())
        dashboard_task = loop.create_task(system.start_dashboard(args.port))

        try:
            loop.run_until_complete(asyncio.gather(control_task, dashboard_task))
        except KeyboardInterrupt:
            logger.info("System shutdown requested")
            system.cleanup()
        finally:
            loop.close()


if __name__ == '__main__':
    main()
