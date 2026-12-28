"""Stable SVD-based matrix inverse and solve with a shared rank tolerance."""

from __future__ import annotations

import numpy as np


def svd_scaled_basis(matrix: np.ndarray) -> tuple[np.ndarray, np.ndarray] | None:
    """Return (U, V S^-1) from a thin SVD if the matrix has full column rank.

    The rank tolerance is max(rows, columns) * machine epsilon * largest
    singular value. Returns None for a non-finite, empty, wide, or rank-deficient
    matrix.
    """
    array = np.asarray(matrix, dtype=float)
    if array.ndim != 2 or array.shape[0] < array.shape[1] or array.shape[1] == 0:
        return None
    if not np.all(np.isfinite(array)):
        return None
    try:
        left, singular_values, right_transposed = np.linalg.svd(array, full_matrices=False)
    except np.linalg.LinAlgError:
        return None
    tolerance = max(array.shape) * np.finfo(float).eps * float(singular_values[0])
    if float(singular_values[-1]) <= tolerance:
        return None
    scaled_basis = right_transposed.T / singular_values
    if not np.all(np.isfinite(scaled_basis)):
        return None
    return left, scaled_basis


def svd_inverse(matrix: np.ndarray) -> np.ndarray | None:
    """Return the inverse of a square full-rank matrix from its SVD, or None."""
    array = np.asarray(matrix, dtype=float)
    if array.ndim != 2 or array.shape[0] != array.shape[1] or array.shape[1] == 0:
        return None
    factors = svd_scaled_basis(array)
    if factors is None:
        return None
    left, scaled_basis = factors
    inverse: np.ndarray = scaled_basis @ left.T
    if not np.all(np.isfinite(inverse)):
        return None
    return inverse


def svd_solve(matrix: np.ndarray, rhs: np.ndarray) -> np.ndarray | None:
    """Solve matrix @ x = rhs through the SVD, or return None when undetermined."""
    array = np.asarray(matrix, dtype=float)
    vector = np.asarray(rhs, dtype=float)
    if array.ndim != 2 or vector.ndim != 1 or array.shape[0] != vector.shape[0]:
        return None
    if not np.all(np.isfinite(vector)):
        return None
    factors = svd_scaled_basis(array)
    if factors is None:
        return None
    left, scaled_basis = factors
    solution: np.ndarray = scaled_basis @ (left.T @ vector)
    if not np.all(np.isfinite(solution)):
        return None
    return solution


__all__ = ["svd_inverse", "svd_scaled_basis", "svd_solve"]
