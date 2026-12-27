"""Stable parameter covariance for nonlinear regression Jacobians."""

from __future__ import annotations

import numpy as np


def jacobian_covariance(jacobian: np.ndarray, sigma2: float) -> np.ndarray | None:
    """Return sigma^2 * inv(J^T J) from the SVD of J, or None if undetermined.

    With J = U S V^T, we have (J^T J)^-1 = V S^-2 V^T. The SVD route
    stays stable when a direct normal-equation inverse loses accuracy.
    """
    matrix = np.asarray(jacobian, dtype=float)
    if matrix.ndim != 2 or matrix.shape[0] < matrix.shape[1] or matrix.shape[1] == 0:
        return None
    if not np.all(np.isfinite(matrix)) or not np.isfinite(sigma2) or sigma2 < 0.0:
        return None
    try:
        _, singular_values, vt = np.linalg.svd(matrix, full_matrices=False)
    except np.linalg.LinAlgError:
        return None
    tolerance = max(matrix.shape) * np.finfo(float).eps * float(singular_values[0])
    if float(singular_values[-1]) <= tolerance:
        return None
    scaled_basis = vt.T / singular_values
    covariance = (scaled_basis * sigma2) @ scaled_basis.T
    if not np.all(np.isfinite(covariance)):
        return None
    return covariance


__all__ = ["jacobian_covariance"]
