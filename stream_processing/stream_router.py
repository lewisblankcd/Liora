"""Routes data through preprocessing pipeline"""

import logging
from typing import Dict, Any

from preprocessing.filtering import FilteringEngine
from preprocessing.normalization import Normalizer
from feature_engineering.feature_fusion import FeatureFusion

logger = logging.getLogger(__name__)


class StreamRouter:
    """Orchestrates data through preprocessing → feature engineering"""

    def __init__(self, config: dict):
        self.config = config
        self.filter_engine = FilteringEngine(config)
        self.normalizer = Normalizer(config)
        self.feature_fusion = FeatureFusion(config)

        logger.info("StreamRouter initialized")

    def process(self, sensor_data: Dict[str, Any]) -> Dict[str, Any]:
        """Process sensor data through full pipeline"""

        # Extract measurement vector from sensor data
        # SensorManager returns data with 'measurement_vector' key containing flat sensor values
        measurement_vector = sensor_data.get('measurement_vector', {})

        # Step 1: Filter raw sensor data
        filtered = self.filter_engine.filter(measurement_vector)

        # Step 2: Normalize to [0,1] or [-1,1]
        normalized = self.normalizer.normalize(filtered)

        # Step 3: Extract features
        features = self.feature_fusion.extract_features(normalized)

        return {
            'timestamp': sensor_data.get('timestamp'),
            'raw': measurement_vector,
            'filtered': filtered,
            'normalized': normalized,
            'features': features
        }
