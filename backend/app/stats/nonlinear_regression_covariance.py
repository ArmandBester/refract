"""Stable parameter covariance for nonlinear regression Jacobians."""

from __future__ import annotations

import numpy as np

from app.stats.stable_linear_algebra import svd_scaled_basis


def jacobian_covariance(jacobian: np.ndarray, sigma2: float) -> np.ndarray | None:
    """Return sigma^2 * inv(J^T J) from the SVD of J, or None if undetermined.

    With J = U S V^T, we have (J^T J)^-1 = V S^-2 V^T. The SVD route
    stays stable when a direct normal-equation inverse loses accuracy.
    """
    if not np.isfinite(sigma2) or sigma2 < 0.0:
        return None
    factors = svd_scaled_basis(jacobian)
    if factors is None:
        return None
    _, scaled_basis = factors
    covariance: np.ndarray = (scaled_basis * sigma2) @ scaled_basis.T
    if not np.all(np.isfinite(covariance)):
        return None
    return covariance


__all__ = ["jacobian_covariance"]
