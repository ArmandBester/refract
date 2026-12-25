"""Shared steps of the ROUT outlier method (Motulsky & Brown, 2006)."""

from __future__ import annotations

import numpy as np
from scipy import stats

P68 = 0.6827


def p68(residuals: np.ndarray) -> float:
    """Return the 68.27th percentile of absolute residuals (R type-7 quantile)."""
    return float(np.quantile(np.abs(residuals), P68, method="linear"))


def rsdr(residuals: np.ndarray, n: int, k: int) -> float:
    """Return the robust standard deviation of residuals with k fitted parameters."""
    return p68(residuals) * n / (n - k)


def tested_count(n: int) -> int:
    """Return the number of largest residuals tested by the Benjamini-Hochberg step."""
    return max(1, (3 * n) // 10)


def outlier_positions(
    residuals: np.ndarray, spread: float, q: float, df: int
) -> tuple[list[bool], dict[int, tuple[float, float, float]]]:
    """Benjamini-Hochberg outlier test over the largest 30% of absolute residuals.

    Returns (flags, test details by position). Points at or beyond the first
    significant residual are flagged, including any tied residuals.
    """
    n = residuals.size
    absolute = np.abs(residuals)
    order = sorted(range(n), key=lambda index: (float(absolute[index]), index))
    start_rank = n - tested_count(n) + 1
    details: dict[int, tuple[float, float, float]] = {}
    flags = [False] * n
    boundary: float | None = None
    for rank in range(start_rank, n + 1):
        position = order[rank - 1]
        threshold = q * (n - (rank - 1)) / n
        t_ratio = float(absolute[position]) / spread
        p_value = float(2.0 * stats.t.sf(t_ratio, df))
        details[position] = (t_ratio, p_value, threshold)
        if p_value <= threshold:
            boundary = float(absolute[position])
            break
    if boundary is not None:
        for position in range(n):
            if float(absolute[position]) >= boundary:
                flags[position] = True
    return flags, details


__all__ = ["P68", "outlier_positions", "p68", "rsdr", "tested_count"]
