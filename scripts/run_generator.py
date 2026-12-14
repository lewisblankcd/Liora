import sys
import os
import json
import argparse
import logging
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent.parent))

from data_sources.synthetic.data_generator import SyntheticDataGenerator


logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def load_config(config_path: str = None) -> dict:
    if config_path is None:
        config_path = Path(__file__).parent.parent / 'config.json'

    with open(config_path, 'r') as f:
        return json.load(f)


def run_generator(scenario: str = 'normal', samples: int = 1000, degradation: float = 0.0, output_file: str = None):
    logger.info("=" * 80)
    logger.info("LIORA SYNTHETIC DATA GENERATOR")
    logger.info("=" * 80)
    logger.info(f"Scenario: {scenario}")
    logger.info(f"Samples: {samples}")
    logger.info(f"Degradation rate: {degradation}")
    logger.info(f"Duration: {samples * 0.1:.1f} seconds ({samples * 0.1 / 60:.1f} minutes)")
    logger.info("=" * 80)

    # Load configuration
    config = load_config()

    # Initialize generator
    generator = SyntheticDataGenerator(
        config=config,
        scenario=scenario,
        degradation_rate=degradation
    )

    data_points = []

    try:
        # Generate data
        logger.info(f"Generating {samples} samples...")
        for i in range(samples):
            data = generator.generate()
            data_points.append(data)

            # Print progress every 100 samples
            if (i + 1) % 100 == 0:
                mv = data['measurement_vector']
                logger.info(
                    f"  [{i + 1:5d}] T_m={mv['T_m']:6.2f}°C | "
                    f"H={mv['H']:5.1f}% | V={mv['V']:6.3f}m/s² | "
                    f"I_p={mv['I_p']:5.2f}A | T_amb={mv['T_amb']:6.2f}°C | "
                    f"D={mv['D']} | Health={data.get('health_index', 1.0):.3f}"
                )

        logger.info(f"✓ Generated {samples} samples successfully")

        # Display sample statistics
        logger.info("\n" + "=" * 80)
        logger.info("GENERATED DATA STATISTICS")
        logger.info("=" * 80)

        temps = [d['measurement_vector']['T_m'] for d in data_points]
        humids = [d['measurement_vector']['H'] for d in data_points]
        vibs = [d['measurement_vector']['V'] for d in data_points]
        currents = [d['measurement_vector']['I_p'] for d in data_points]

        logger.info(
            f"Temperature (T_m):   min={min(temps):.2f}°C, max={max(temps):.2f}°C, avg={sum(temps) / len(temps):.2f}°C")
        logger.info(
            f"Humidity (H):        min={min(humids):.1f}%, max={max(humids):.1f}%, avg={sum(humids) / len(humids):.1f}%")
        logger.info(
            f"Vibration (V):       min={min(vibs):.4f}m/s², max={max(vibs):.4f}m/s², avg={sum(vibs) / len(vibs):.4f}m/s²")
        logger.info(
            f"Current (I_p):       min={min(currents):.2f}A, max={max(currents):.2f}A, avg={sum(currents) / len(currents):.2f}A")

        # Save to file if requested
        if output_file:
            import csv
            output_path = Path(output_file)
            output_path.parent.mkdir(parents=True, exist_ok=True)

            logger.info(f"\nSaving to {output_path}...")
            with open(output_path, 'w', newline='') as f:
                writer = csv.DictWriter(f, fieldnames=[
                    'timestamp', 'scenario', 'T_m', 'H', 'V', 'I_p', 'T_amb', 'D',
                    'dT_dt', 'dV_dt', 'health_index'
                ])
                writer.writeheader()

                for data in data_points:
                    mv = data['measurement_vector']
                    deriv = data.get('derivatives', {})
                    writer.writerow({
                        'timestamp': data['timestamp'],
                        'scenario': data['scenario'],
                        'T_m': mv['T_m'],
                        'H': mv['H'],
                        'V': mv['V'],
                        'I_p': mv['I_p'],
                        'T_amb': mv['T_amb'],
                        'D': mv['D'],
                        'dT_dt': deriv.get('dT_dt', 0),
                        'dV_dt': deriv.get('dV_dt', 0),
                        'health_index': data.get('health_index', 1.0)
                    })

            logger.info(f"✓ Saved {samples} samples to {output_path}")

        logger.info("\n" + "=" * 80)
        logger.info(f"SCENARIO: {scenario.upper()}")
        if scenario == 'normal':
            logger.info("  → Stable operation, small oscillations around setpoint")
        elif scenario == 'fault':
            logger.info("  → Door left open, rising temperatures and humidity")
        elif scenario == 'stress':
            logger.info("  → Thermal cycling, high vibration, rapid fluctuations")
        elif scenario == 'degradation':
            logger.info("  → Progressive bearing wear, mechanical degradation")
        logger.info("=" * 80)

        return data_points

    except Exception as e:
        logger.error(f"Error during generation: {e}", exc_info=True)
        sys.exit(1)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(
        description='Generate synthetic sensor data for LIORA cold storage system',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
Examples:
  # Generate normal operation data (1000 samples = ~100 seconds)
  python run_generator.py --scenario normal --samples 1000

  # Generate degradation scenario with health decline
  python run_generator.py --scenario degradation --samples 5000 --degradation 0.0005

  # Generate fault scenario and save to CSV
  python run_generator.py --scenario fault --samples 500 --output data/fault_data.csv

  # Generate stress test data
  python run_generator.py --scenario stress --samples 2000
        '''
    )

    parser.add_argument(
        '--scenario',
        choices=['normal', 'fault', 'stress', 'degradation'],
        default='normal',
        help='Data generation scenario (default: normal)'
    )

    parser.add_argument(
        '--samples',
        type=int,
        default=1000,
        help='Number of samples to generate (default: 1000, ~100 seconds at 10Hz)'
    )

    parser.add_argument(
        '--degradation',
        type=float,
        default=0.0,
        help='Health degradation rate per sample (0.0-1.0, default: 0.0)'
    )

    parser.add_argument(
        '--output',
        type=str,
        default=None,
        help='Save output to CSV file (e.g., data/output.csv)'
    )

    args = parser.parse_args()

    # Validate arguments
    if not 0.0 <= args.degradation <= 1.0:
        logger.error("Degradation rate must be between 0.0 and 1.0")
        sys.exit(1)

    if args.samples < 1:
        logger.error("Samples must be >= 1")
        sys.exit(1)

    # Run generator
    run_generator(
        scenario=args.scenario,
        samples=args.samples,
        degradation=args.degradation,
        output_file=args.output
    )
