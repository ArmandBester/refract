"""Horn's parallel analysis thresholds for correlation PCA."""

from __future__ import annotations

import numpy as np

MAX_PARALLEL_CELLS = 50_000_000


def _correlation_eigenvalues(sample: np.ndarray) -> np.ndarray:
    """Return correlation-matrix eigenvalues in descending order for one sample."""
    n_rows, n_columns = sample.shape
    if n_rows < 2 or n_columns < 2:
        raise ValueError("Parallel analysis samples need at least two rows and columns.")
    centered = sample - sample.mean(axis=0, keepdims=True)
    standard_deviations = sample.std(axis=0, ddof=1, keepdims=True)
    if np.any(~np.isfinite(standard_deviations)) or np.any(standard_deviations <= 0.0):
        raise ValueError("A parallel analysis random sample has zero variance.")
    standardized = centered / standard_deviations
    correlation = standardized.T @ standardized / (n_rows - 1)
    if not np.all(np.isfinite(correlation)):
        raise ValueError("A parallel analysis sample has non-finite values.")
    try:
        eigenvalues = np.linalg.eigvalsh(correlation)
    except np.linalg.LinAlgError as exc:
        raise ValueError("A parallel analysis sample is not computable.") from exc
    if not np.all(np.isfinite(eigenvalues)):
        raise ValueError("A parallel analysis sample is not computable.")
    return eigenvalues[::-1]


def _percentile_thresholds(
    eigen_rows: np.ndarray,
    percentile: float,
) -> list[float]:
    n_columns = eigen_rows.shape[1]
    return [
        float(np.percentile(eigen_rows[:, component], percentile, method="linear"))
        for component in range(n_columns)
    ]


def parallel_thresholds_from_samples(
    samples: np.ndarray,
    percentile: float,
) -> list[float]:
    """Return per-component thresholds from fixed (replicates, rows, columns) samples."""
    array = np.asarray(samples, dtype=float)
    if array.ndim != 3:
        raise ValueError("Parallel analysis samples must have shape (replicates, rows, columns).")
    replicates, n_rows, n_columns = array.shape
    if replicates < 1:
        raise ValueError("Parallel analysis needs at least one replicate.")
    eigen_rows = np.empty((replicates, n_columns), dtype=float)
    for replicate in range(replicates):
        eigen_rows[replicate] = _correlation_eigenvalues(array[replicate])
    return _percentile_thresholds(eigen_rows, percentile)


def parallel_thresholds(
    n_rows: int,
    n_columns: int,
    replicates: int,
    percentile: float,
    seed: int,
) -> list[float]:
    """Return per-component thresholds from seeded standard-normal samples."""
    rng = np.random.default_rng(seed)
    eigen_rows = np.empty((replicates, n_columns), dtype=float)
    for replicate in range(replicates):
        sample = rng.standard_normal((n_rows, n_columns))
        eigen_rows[replicate] = _correlation_eigenvalues(sample)
    return _percentile_thresholds(eigen_rows, percentile)


__all__ = [
    "MAX_PARALLEL_CELLS",
    "parallel_thresholds",
    "parallel_thresholds_from_samples",
]
