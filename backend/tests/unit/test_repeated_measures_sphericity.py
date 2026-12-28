from __future__ import annotations

import numpy as np

from app.stats.repeated_measures_sphericity import sphericity_eigenvalues


def test_sphericity_eigenvalues_returns_none_for_singular_covariance() -> None:
    covariance = np.ones((3, 3))
    assert sphericity_eigenvalues(covariance) is None


def test_sphericity_eigenvalues_returns_finite_values_for_valid_covariance() -> None:
    covariance = np.array([[2.0, 0.5], [0.5, 1.0]])
    eigenvalues = sphericity_eigenvalues(covariance)
    assert eigenvalues is not None
    assert eigenvalues.size == 1
    assert np.all(np.isfinite(eigenvalues))
