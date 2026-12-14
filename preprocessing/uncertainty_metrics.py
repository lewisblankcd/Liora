"""Variance and confidence bound estimation"""

import numpy as np
import logging
from typing import Tuple

logger = logging.getLogger(__name__)


class UncertaintyEstimator:
    """Quantify sensor uncertainty and confidence bounds"""

    def __init__(self, window_size: int = 10):
        self.window_size = window_size
        self.history = []

        logger.info(f"UncertaintyEstimator initialized with window_size={window_size}")

    def update(self, value: float):
        """Add value to history"""
        self.history.append(value)
        if len(self.history) > self.window_size:
            self.history.pop(0)

    def get_variance(self) -> float:
        """Estimate variance from window"""
        if len(self.history) < 2:
            return 0.0
        return float(np.var(self.history))

    def get_std(self) -> float:
        """Estimate standard deviation"""
        if len(self.history) < 2:
            return 0.0
        return float(np.std(self.history))

    def get_confidence_bounds(self, confidence: float = 0.95) -> Tuple[float, float]:
        """
        Get confidence bounds for current value
        confidence: 0.95 = 95% CI (~2σ)
        """
        if len(self.history) < 2:
            val = self.history[0] if self.history else 0.0
            return (val, val)

        mean = np.mean(self.history)
        std = np.std(self.history)

        # Z-score for 95% CI ≈ 1.96
        z_score = 1.96 if confidence == 0.95 else 1.0
        margin = z_score * std

        return (mean - margin, mean + margin)

    def reset(self):
        """Clear history"""
        self.history = []
