"""Shared sphericity helpers for repeated-measures ANOVA modules."""

from __future__ import annotations

import math

import numpy as np


def sphericity_eigenvalues(
    covariance: np.ndarray, *, tolerance: float = 1e-12
) -> np.ndarray | None:
    """Return valid contrast eigenvalues for a sphericity covariance matrix.

    The reduced QR basis, its rank, the symmetric eigenvalue decomposition, and
    the resulting eigenvalues are all checked. ``None`` means the matrix is
    singular or not computable.
    """
    matrix = np.asarray(covariance, dtype=float)
    if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1] or matrix.shape[0] < 2:
        return None

    dimension = matrix.shape[0]
    base = np.eye(dimension)[:, 1:] - np.eye(dimension)[:, :1]
    try:
        contrast, triangular = np.linalg.qr(base, mode="reduced")
    except np.linalg.LinAlgError:
        return None
    diagonal = np.abs(np.diag(triangular))
    if diagonal.size == 0 or float(diagonal.min()) <= float(diagonal.max()) * tolerance:
        return None

    contrast_covariance = contrast.T @ matrix @ contrast
    contrast_covariance = (contrast_covariance + contrast_covariance.T) / 2.0
    if not np.all(np.isfinite(contrast_covariance)):
        return None
    try:
        raw_eigenvalues = np.linalg.eigvalsh(contrast_covariance)
    except np.linalg.LinAlgError:
        return None
    if not np.all(np.isfinite(raw_eigenvalues)):
        return None

    eigenvalues = np.clip(raw_eigenvalues, 0.0, None)
    max_eigenvalue = float(eigenvalues.max()) if eigenvalues.size else 0.0
    if (
        not math.isfinite(max_eigenvalue)
        or max_eigenvalue <= 0.0
        or float(eigenvalues.min()) <= max_eigenvalue * tolerance
    ):
        return None

    trace = float(eigenvalues.sum())
    determinant = float(np.prod(eigenvalues))
    if not (
        math.isfinite(trace)
        and trace > 0.0
        and math.isfinite(determinant)
        and determinant > 0.0
    ):
        return None
    return eigenvalues
