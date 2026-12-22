"""Multiple-comparison p-value adjustments for multiple t tests.

Bonferroni and Benjamini-Hochberg follow base R ``p.adjust()``. The
Benjamini-Krieger-Yekutieli (2006) two-stage adaptive Benjamini-Hochberg
procedure follows the published procedure: first test at
``q' = q / (1 + q)``, estimate the null count from the number rejected in
stage one, then test at ``q'' = q' * m / m0``. Its adjusted p-value is the
smallest ``q`` for which the procedure rejects that comparison, found by
bisection on ``[0, 1]``.
"""

from __future__ import annotations

from app.stats.multiple_t_models import MultipleTAdjustment

__all__ = ["adjust_p_values"]


def _bonferroni(p_values: list[float]) -> list[float]:
    m = len(p_values)
    return [min(1.0, value * m) for value in p_values]


def _benjamini_hochberg(p_values: list[float]) -> list[float]:
    m = len(p_values)
    if m == 0:
        return []
    order = sorted(range(m), key=lambda index: p_values[index])
    sorted_p = [p_values[index] for index in order]
    adjusted = [min(1.0, value * m / (rank + 1)) for rank, value in enumerate(sorted_p)]
    for rank in range(m - 2, -1, -1):
        adjusted[rank] = min(adjusted[rank], adjusted[rank + 1])
    result = [0.0] * m
    for rank, index in enumerate(order):
        result[index] = adjusted[rank]
    return result


def _bky_rejection_mask(bh: list[float], q: float) -> list[bool]:
    if not bh:
        return []
    m = len(bh)
    q1 = q / (1.0 + q)
    r1 = sum(1 for value in bh if value <= q1)
    m0 = max(1, m - r1)
    q2 = q1 * m / m0
    return [value <= q2 for value in bh]


def _benjamini_krieger_yekutieli(p_values: list[float]) -> list[float]:
    m = len(p_values)
    if m == 0:
        return []
    bh = _benjamini_hochberg(p_values)
    at_zero = _bky_rejection_mask(bh, 0.0)
    at_one = _bky_rejection_mask(bh, 1.0)
    adjusted: list[float] = []
    for index in range(m):
        if at_zero[index]:
            adjusted.append(0.0)
            continue
        if not at_one[index]:
            adjusted.append(1.0)
            continue
        lower = 0.0
        upper = 1.0
        for _ in range(70):
            middle = (lower + upper) / 2.0
            if _bky_rejection_mask(bh, middle)[index]:
                upper = middle
            else:
                lower = middle
        adjusted.append(upper)
    return adjusted


def adjust_p_values(p_values: list[float], method: MultipleTAdjustment) -> list[float]:
    """Return adjusted p-values in the input order for the selected method."""
    if method == "bonferroni":
        return _bonferroni(p_values)
    if method == "benjamini_hochberg":
        return _benjamini_hochberg(p_values)
    return _benjamini_krieger_yekutieli(p_values)
