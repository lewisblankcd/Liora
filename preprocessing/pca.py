"""Dimensionality reduction via PCA"""

import logging
import numpy as np
from sklearn.decomposition import PCA

logger = logging.getLogger(__name__)


class PCAReducer:
    """Principal Component Analysis for feature reduction"""

    def __init__(self, n_components: int = 2):
        self.n_components = n_components
        self.pca = PCA(n_components=n_components)
        self.fitted = False

        logger.info(f"PCAReducer initialized with {n_components} components")

    def fit(self, X: np.ndarray):
        """Fit PCA on training data"""
        self.pca.fit(X)
        self.fitted = True
        logger.info(f"PCA fitted. Variance explained: {self.pca.explained_variance_ratio_}")

    def transform(self, X: np.ndarray) -> np.ndarray:
        """Transform data to PC space"""
        if not self.fitted:
            logger.warning("PCA not fitted, returning original data")
            return X
        return self.pca.transform(X)

    def fit_transform(self, X: np.ndarray) -> np.ndarray:
        """Fit and transform in one step"""
        return self.pca.fit_transform(X)

    def inverse_transform(self, X_pca: np.ndarray) -> np.ndarray:
        """Reconstruct from PC space"""
        if not self.fitted:
            return X_pca
        return self.pca.inverse_transform(X_pca)

    def get_variance_explained(self) -> float:
        """Get cumulative variance explained"""
        return float(np.sum(self.pca.explained_variance_ratio_))
