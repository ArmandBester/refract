"""Design matrices and sequential Type I sums of squares for N-way ANOVA."""

from __future__ import annotations

from itertools import combinations, product

import numpy as np

MAX_DESIGN_COLUMNS = 10_000


def design_column_count(level_counts: list[int]) -> int:
    """Return the number of columns in the full factorial design matrix."""
    count = 1
    for level_count in level_counts:
        count *= level_count
    return count


def term_factor_indices(factor_count: int) -> list[tuple[int, ...]]:
    """Return model terms in base R `aov(y ~ F1 * F2 * ...)` order."""
    terms: list[tuple[int, ...]] = []
    for size in range(1, factor_count + 1):
        terms.extend(combinations(range(factor_count), size))
    return terms


def build_design(
    factor_indices: np.ndarray, level_counts: list[int]
) -> tuple[np.ndarray, list[int]]:
    """Build the full dummy design matrix and the end column of each term."""
    sample_count, factor_count = factor_indices.shape
    columns: list[np.ndarray] = [np.ones(sample_count, dtype=float)]
    term_ends: list[int] = []
    for term in term_factor_indices(factor_count):
        level_ranges = [range(1, level_counts[index]) for index in term]
        for levels in product(*level_ranges):
            column = np.ones(sample_count, dtype=bool)
            for factor, level in zip(term, levels, strict=True):
                column &= factor_indices[:, factor] == level
            columns.append(column.astype(float))
        term_ends.append(len(columns))
    return np.column_stack(columns), term_ends


def _sse_for_design(y: np.ndarray, x: np.ndarray) -> tuple[float, int]:
    if x.size == 0:
        return float(np.dot(y, y)), 0
    if not (np.all(np.isfinite(x)) and np.all(np.isfinite(y))):
        return float("nan"), 0
    try:
        coefficients, _, rank, _ = np.linalg.lstsq(x, y, rcond=None)
    except np.linalg.LinAlgError:
        return float("nan"), 0
    if not np.all(np.isfinite(coefficients)) or rank < 1:
        return float("nan"), 0
    residuals = y - x @ coefficients
    if not np.all(np.isfinite(residuals)):
        return float("nan"), 0
    return float(np.dot(residuals, residuals)), int(rank)


def sequential_sums_of_squares(
    y: np.ndarray, design: np.ndarray, term_ends: list[int]
) -> tuple[list[tuple[float, int]], float, int, float]:
    """Return per-term (SS, df), residual SSE, full rank, and total SSE."""
    intercept = design[:, :1]
    sse_previous, rank_previous = _sse_for_design(y, intercept)
    total_sse = sse_previous
    effects: list[tuple[float, int]] = []
    for end in term_ends:
        sse_current, rank_current = _sse_for_design(y, design[:, :end])
        effects.append((sse_previous - sse_current, rank_current - rank_previous))
        sse_previous = sse_current
        rank_previous = rank_current
    return effects, sse_previous, rank_previous, total_sse


__all__ = [
    "MAX_DESIGN_COLUMNS",
    "build_design",
    "design_column_count",
    "sequential_sums_of_squares",
    "term_factor_indices",
]
