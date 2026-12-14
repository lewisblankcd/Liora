"""Feature fusion: combines all feature types into φ(t) vector"""

import logging
import numpy as np
from typing import Dict, Any

from .thermal_features import ThermalFeatures
from .electrical_features import ElectricalFeatures
from .trend_features import TrendFeatures

logger = logging.getLogger(__name__)


class FeatureFusion:
    """Fuses thermal, electrical, and trend features into feature vector"""

    def __init__(self, config: dict):
        self.config = config
        self.thermal = ThermalFeatures(target_temp=config['control'].get('target_temperature_c', 4.0))
        self.electrical = ElectricalFeatures()
        self.trends = TrendFeatures(window_size=config['preprocessing'].get('window_size', 100))

        logger.info("FeatureFusion initialized")

    def extract_features(self, sensor_data: Dict[str, float]) -> Dict[str, Any]:
        """Extract complete feature vector φ(t)"""

        # Extract from each feature extractor
        thermal_features = self.thermal.extract(sensor_data)
        electrical_features = self.electrical.extract(sensor_data)
        trend_features = self.trends.extract(sensor_data)

        # Combine into single feature vector
        phi_t = {
            **thermal_features,
            **electrical_features,
            **trend_features
        }

        # Create numpy array for optimization algorithms
        phi_array = np.array([
            thermal_features.get('dT_dt', 0),
            thermal_features.get('dH_dt', 0),
            thermal_features.get('thermal_load', 0),
            thermal_features.get('temp_error', 0),
            electrical_features.get('power_w', 0),
            electrical_features.get('current_stress', 0),
            electrical_features.get('voltage_deviation', 0),
            electrical_features.get('current_spike', 0),
            electrical_features.get('peltier_efficiency', 0),
            trend_features.get('temp_trend', 0),
            trend_features.get('temp_variance', 0),
            trend_features.get('current_trend', 0),
            trend_features.get('degradation_score', 0),
        ])

        phi_t['vector'] = phi_array
        phi_t['n_features'] = len(phi_array)

        return phi_t

    def get_feature_names(self) -> list:
        """Get ordered list of feature names"""
        return [
            'dT_dt', 'dH_dt', 'thermal_load', 'temp_error',
            'power_w', 'current_stress', 'voltage_deviation', 'current_spike', 'peltier_efficiency',
            'temp_trend', 'temp_variance', 'current_trend', 'degradation_score'
        ]

    def reset(self):
        """Reset all feature extractors"""
        self.thermal.reset()
        self.electrical.reset()
        self.trends.reset()
