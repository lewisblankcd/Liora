"""Test complete data pipeline"""

import pytest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from stream_processing.stream_router import StreamRouter
from preprocessing.filtering import FilteringEngine
from feature_engineering.feature_fusion import FeatureFusion


@pytest.fixture
def config():
    """Sample configuration"""
    return {
        'preprocessing': {
            'filter_type': 'ema',
            'ema_alpha': 0.3,
            'window_size': 10,
            'normalize': True
        },
        'control': {
            'target_temperature_c': 4.0,
            'min_temperature_c': 0.0,
            'max_temperature_c': 8.0,
            'max_current_a': 5.0
        }
    }


def test_filtering_engine(config):
    """Test filtering"""
    engine = FilteringEngine(config)

    sensor_data = {
        'temperature_c': 4.2,
        'humidity_percent': 50.0,
        'current_a': 2.5,
        'voltage_v': 12.0
    }

    filtered = engine.filter(sensor_data)

    assert 'temperature_c' in filtered
    assert 0 <= filtered['temperature_c'] <= 50  # Reasonable range


def test_feature_fusion(config):
    """Test feature extraction"""
    fusion = FeatureFusion(config)

    sensor_data = {
        'temperature_c': 4.2,
        'humidity_percent': 50.0,
        'current_a': 2.5,
        'voltage_v': 12.0
    }

    features = fusion.extract_features(sensor_data)

    assert 'vector' in features
    assert features['n_features'] == 13
    assert len(features['vector']) == 13


def test_stream_router(config):
    """Test complete routing"""
    router = StreamRouter(config)

    sensor_data = {
        'timestamp': '2024-02-21T00:00:00Z',
        'sensors': {
            'temperature_c': 4.2,
            'humidity_percent': 50.0,
            'current_a': 2.5,
            'voltage_v': 12.0
        }
    }

    processed = router.process(sensor_data)

    assert 'raw' in processed
    assert 'filtered' in processed
    assert 'normalized' in processed
    assert 'features' in processed
    assert 'vector' in processed['features']


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
