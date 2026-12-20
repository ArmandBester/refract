"""ROUT outlier detection for Column tables.

Implements the method of Motulsky & Brown (2006), "Detecting outliers when fitting
data with nonlinear regression - a new method based on robust nonlinear regression
and the false discovery rate", BMC Bioinformatics 7:123, for a constant model
(K = 1 parameter, the robust center).

Steps (paper, Methods):
1. Fit the location with robust regression under a Lorentzian merit function.
   RSDR = P68(|residuals|) * N / (N - K), where P68 is the 68.27 percentile with
   proportional interpolation.
2. Rank |residuals| from low to high and test the largest 30% with the
   Benjamini-Hochberg false discovery rate at level Q (default 1%).
3. Remove the flagged points and refit with ordinary least squares (the mean).

See ``docs/stats/rout.md`` for formulas and validation notes.
"""

from __future__ import annotations

import math

import numpy as np
from scipy import stats

from app.stats.column_data import parse_numeric_column, power_of_two_scale
from app.stats.rout_checks import build_checks
from app.stats.rout_models import (
    RoutColumnResult,
    RoutInput,
    RoutInputError,
    RoutParams,
    RoutPoint,
    RoutResult,
)
from app.stats.rout_summary import summarize_rout

__all__ = [
    "RoutColumnResult",
    "RoutInput",
    "RoutInputError",
    "RoutParams",
    "RoutPoint",
    "RoutResult",
    "compute_rout",
    "summarize_rout",
]

_P68 = 0.6827
_MAX_ITERATIONS = 200


def _p68(values: np.ndarray) -> float:
    return float(np.quantile(np.abs(values), _P68, method="linear"))


def _rsdr(residuals: np.ndarray, n: int, k: int = 1) -> float:
    return _p68(residuals) * n / (n - k)


def _robust_center(values: np.ndarray) -> tuple[float, float]:
    """Adaptive Lorentzian location fit from Motulsky & Brown (2006), K = 1.

    With RSDR held fixed during a step, the merit function
    ``sum log(1 + ((y_i - m) / RSDR)^2)`` has gradient proportional to
    ``sum (m - y_i) / (RSDR^2 + (y_i - m)^2)`` and Hessian proportional to
    ``sum 1 / (1 + ((y_i - m) / RSDR)^2)``. The resulting Gauss-Newton step is
    the weighted mean with weights ``1 / (1 + (r_i / RSDR)^2)``. After each
    accepted step RSDR is recomputed from the new residuals.
    """
    n = values.size
    center = float(np.median(values))
    for _ in range(_MAX_ITERATIONS):
        residuals = values - center
        rsdr = _rsdr(residuals, n)
        if rsdr <= 0:
            return center, 0.0
        with np.errstate(over="ignore", invalid="ignore"):
            weights = 1.0 / (1.0 + (residuals / rsdr) ** 2)
        total_weight = float(np.sum(weights))
        if total_weight <= 0 or not math.isfinite(total_weight):
            break
        new_center = float(np.sum(weights * values) / total_weight)
        converged = abs(new_center - center) <= 1e-13 * max(1.0, abs(new_center))
        center = new_center
        if converged:
            break
    final_residuals = values - center
    return center, _rsdr(final_residuals, n)


def _outlier_positions(
    residuals: np.ndarray, rsdr: float, q: float, n: int
) -> tuple[list[bool], dict[int, tuple[float, float, float]]]:
    """Benjamini-Hochberg outlier loop over the largest 30% of |residuals|.

    Returns (flags, test details by row position). Points at or beyond the first
    significant residual are flagged, including any tied residuals.
    """
    absolute = np.abs(residuals)
    order = sorted(range(n), key=lambda index: (float(absolute[index]), index))
    df = n - 1
    # At most 30% of residuals (the furthest ones) are tested; always test at least one.
    tested_count = max(1, (3 * n) // 10)
    start_rank = n - tested_count + 1
    details: dict[int, tuple[float, float, float]] = {}
    flags = [False] * n
    boundary: float | None = None
    for rank in range(start_rank, n + 1):
        position = order[rank - 1]
        threshold = q * (n - (rank - 1)) / n
        t_ratio = float(absolute[position]) / rsdr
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


def _analyze_column(
    column_index: int, title: str, rows: list[list[str | None]], params: RoutParams
) -> RoutColumnResult:
    parsed = parse_numeric_column(rows, column_index)
    n = len(parsed.values)
    notes: list[str] = []
    if parsed.non_numeric:
        notes.append(f"{parsed.non_numeric} non-numeric or non-finite cell(s) were ignored.")

    def unavailable(note: str) -> RoutColumnResult:
        return RoutColumnResult(
            column_index=column_index,
            title=title,
            n=n,
            missing=parsed.missing,
            non_numeric=parsed.non_numeric,
            available=False,
            q=params.q,
            note=note,
            notes=notes,
        )

    if n < 3:
        return unavailable("Requires at least 3 numeric values")
    raw = np.asarray(parsed.values, dtype=float)
    if float(np.min(raw)) == float(np.max(raw)):
        return unavailable("All values are identical; ROUT is undefined")

    scale = power_of_two_scale(float(np.max(np.abs(raw))))
    values = raw / scale
    center, rsdr = _robust_center(values)
    if not (math.isfinite(center) and math.isfinite(rsdr)) or rsdr <= 0:
        return unavailable("Robust spread could not be computed for these data")
    center_original = float(center * scale)
    rsdr_original = float(rsdr * scale)
    if not (math.isfinite(center_original) and math.isfinite(rsdr_original)):
        return unavailable("Robust center or spread exceeds the representable range")

    residuals = values - center
    flags, details = _outlier_positions(residuals, rsdr, params.q, n)

    points: list[RoutPoint] = []
    for position in range(n):
        detail = details.get(position)
        residual_original = float(residuals[position]) * scale
        points.append(
            RoutPoint(
                row_index=parsed.row_indices[position],
                value=float(raw[position]),
                residual=(residual_original if math.isfinite(residual_original) else None),
                tested=detail is not None,
                t_ratio=detail[0] if detail is not None else None,
                p_value=detail[1] if detail is not None else None,
                threshold=detail[2] if detail is not None else None,
                is_outlier=flags[position],
            )
        )

    kept = values[np.asarray([not flag for flag in flags])]
    trimmed_n = int(kept.size)
    trimmed_mean_scaled = float(np.mean(kept)) if trimmed_n > 0 else None
    trimmed_sd_scaled = float(np.std(kept, ddof=1)) if trimmed_n >= 2 else None
    trimmed_mean = (
        trimmed_mean_scaled * scale
        if trimmed_mean_scaled is not None and math.isfinite(trimmed_mean_scaled * scale)
        else None
    )
    trimmed_sd = (
        trimmed_sd_scaled * scale
        if trimmed_sd_scaled is not None and math.isfinite(trimmed_sd_scaled * scale)
        else None
    )
    trimmed_sem = (
        trimmed_sd_scaled / math.sqrt(trimmed_n) * scale
        if trimmed_sd_scaled is not None
        and math.isfinite(trimmed_sd_scaled / math.sqrt(trimmed_n) * scale)
        else None
    )
    outlier_count = sum(1 for flag in flags if flag)
    tested_count = max(1, (3 * n) // 10)
    if outlier_count > tested_count:
        notes.append(
            "Residuals tied at the outlier boundary caused more than 30% of "
            "the values to be flagged."
        )
    untested_outliers = [point for point in points if point.is_outlier and not point.tested]
    if untested_outliers:
        notes.append(
            "Tied residuals at the outlier boundary were flagged even though "
            "they were outside the tested 30%."
        )

    return RoutColumnResult(
        column_index=column_index,
        title=title,
        n=n,
        missing=parsed.missing,
        non_numeric=parsed.non_numeric,
        available=True,
        q=params.q,
        robust_center=center_original,
        rsdr=rsdr_original,
        df=n - 1,
        points=points,
        outlier_count=outlier_count,
        trimmed_n=trimmed_n,
        trimmed_mean=trimmed_mean,
        trimmed_sd=trimmed_sd,
        trimmed_sem=trimmed_sem,
        notes=notes,
    )


def compute_rout(data: RoutInput, params: RoutParams) -> RoutResult:
    """Flag outliers with ROUT in every column of a Column table."""
    if data.kind != "column":
        raise RoutInputError("ROUT outlier detection is supported for Column tables.")
    if not data.column_titles:
        raise RoutInputError("The table has no columns.")
    columns = [
        _analyze_column(index, title, data.rows, params)
        for index, title in enumerate(data.column_titles)
    ]
    return RoutResult(
        table_id=data.table_id,
        table_name=data.table_name,
        kind=data.kind,
        params=params,
        columns=columns,
        checks=build_checks(params, columns),
        summary=summarize_rout(params, columns),
    )
