#!/usr/bin/env python3
"""
LIORA System Main Runner

Execute complete autonomous cold storage control system from start to finish
"""

import logging
import sys
import argparse
from pathlib import Path

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Import orchestrator
from system_orchestrator import LIORAOrchestrator


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description="LIORA Autonomous Cold Storage Control System",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
EXAMPLES:
  # Run 100 cycles with synthetic data
  python run_system.py --cycles 100

  # Run with real sensors for 1 hour
  python run_system.py --cycles 36000 --real

  # Run degradation scenario for 5000 cycles
  python run_system.py --cycles 5000 --scenario degradation

  # Save results to CSV
  python run_system.py --cycles 1000 --output results.csv
        """
    )

    parser.add_argument(
        '--cycles',
        type=int,
        default=100,
        help='Number of control cycles to run (default: 100)'
    )
    parser.add_argument(
        '--real',
        action='store_true',
        help='Use real sensors (Raspberry Pi) instead of synthetic data'
    )
    parser.add_argument(
        '--scenario',
        type=str,
        default='auto',
        choices=['auto', 'normal', 'fault', 'stress', 'degradation'],
        help='Scenario mode (default: auto-detect)'
    )
    parser.add_argument(
        '--output',
        type=str,
        help='Save telemetry to CSV file'
    )
    parser.add_argument(
        '--log-interval',
        type=int,
        default=10,
        help='Log summary every N cycles (default: 10)'
    )
    parser.add_argument(
        '--config',
        type=str,
        default='config.json',
        help='Path to configuration file (default: config.json)'
    )

    args = parser.parse_args()

    try:
        # Initialize orchestrator
        logger.info("Initializing LIORA Orchestrator...")
        orchestrator = LIORAOrchestrator(
            config_path=args.config,
            use_synthetic=not args.real,
            scenario=args.scenario
        )

        # Run autonomous control
        logger.info(f"Starting autonomous run: {args.cycles} cycles")
        orchestrator.run_autonomous(
            num_cycles=args.cycles,
            log_interval=args.log_interval
        )

        # Save results if requested
        if args.output:
            orchestrator.save_telemetry_to_csv(args.output)

        logger.info("✓ System run completed successfully")
        return 0

    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
        return 1


if __name__ == '__main__':
    sys.exit(main())
