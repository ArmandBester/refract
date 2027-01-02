"""Area under the curve for XY tables using the trapezoidal rule."""

from __future__ import annotations

import numpy as np

from app.stats.area_under_curve_models import (
    AreaUnderCurveInput,
    AreaUnderCurveInputError,
    AreaUnderCurveParams,
    AreaUnderCurveResult,
    AreaUnderCurveYResult,
)
from app.stats.column_data import cell_at, classify_cell
from app.stats.common import AssumptionCheck


def _interpolate(x: float, xs: list[float], ys: list[float]) -> float | None:
    """Linearly interpolate y at x using the sorted (xs, ys) points."""
    for i in range(len(xs) - 1):
        if xs[i] <= x <= xs[i + 1]:
            span = xs[i + 1] - xs[i]
            if span != 0:
                return ys[i] + (x - xs[i]) / span * (ys[i + 1] - ys[i])
    return None


def _auc_from_pairs(
    pairs: list[tuple[float, float]],
    baseline: float,
    x_from: float | None,
    x_to: float | None,
    interpolate: bool,
    sort_by_x: bool = False,
) -> float:
    """Trapezoidal AUC for a list of pairs, with optional range filter and interpolation."""
    if not pairs:
        return 0.0
    # Filter by range.
    selected = [
        pair
        for pair in pairs
        if (x_from is None or pair[0] >= x_from)
        and (x_to is None or pair[0] <= x_to)
    ]
    if not selected:
        return 0.0
    if not interpolate and not sort_by_x:
        xs = np.asarray([pair[0] for pair in selected], dtype=float)
        ys = np.asarray([pair[1] for pair in selected], dtype=float)
        return float(np.trapezoid(ys - baseline, xs))
    full_sorted = sorted(pairs, key=lambda pair: pair[0])
    fxs = [pair[0] for pair in full_sorted]
    fys = [pair[1] for pair in full_sorted]
    ordered = sorted(selected, key=lambda pair: pair[0])
    xs_sorted = [pair[0] for pair in ordered]
    working = list(ordered)
    if interpolate:
        if x_from is not None and len(fxs) >= 2 and x_from not in xs_sorted:
            y_interp = _interpolate(x_from, fxs, fys)
            if y_interp is not None:
                working.append((x_from, y_interp))
        if x_to is not None and len(fxs) >= 2 and x_to not in xs_sorted:
            y_interp = _interpolate(x_to, fxs, fys)
            if y_interp is not None:
                working.append((x_to, y_interp))
    if len(working) < 2:
        xs = np.asarray([pair[0] for pair in selected], dtype=float)
        ys = np.asarray([pair[1] for pair in selected], dtype=float)
        return float(np.trapezoid(ys - baseline, xs))
    ordered_working = sorted(working, key=lambda pair: pair[0])
    xs = np.asarray([pair[0] for pair in ordered_working], dtype=float)
    ys = np.asarray([pair[1] for pair in ordered_working], dtype=float)
    return float(np.trapezoid(ys - baseline, xs))


def compute_area_under_curve(
    data: AreaUnderCurveInput, params: AreaUnderCurveParams
) -> AreaUnderCurveResult:
    if data.kind != "xy":
        raise AreaUnderCurveInputError("Area under the curve is supported for XY tables.")
    if not data.columns:
        raise AreaUnderCurveInputError("The table has no columns.")
    if any(column.role not in {"x", "y"} for column in data.columns):
        raise AreaUnderCurveInputError("XY tables only allow x and y columns.")

    x_indices = [i for i, column in enumerate(data.columns) if column.role == "x"]
    y_indices = [i for i, column in enumerate(data.columns) if column.role == "y"]
    if len(x_indices) != 1:
        raise AreaUnderCurveInputError(
            "Area under the curve requires exactly one X column; "
            f"this table has {len(x_indices)}."
        )
    if not y_indices:
        raise AreaUnderCurveInputError(
            "Area under the curve requires at least one Y column."
        )

    x_index = x_indices[0]
    x_title = data.columns[x_index].title
    baseline = params.baseline
    x_from = params.x_from
    x_to = params.x_to
    interpolate_boundaries = params.interpolate_boundaries
    normalize = params.normalize
    if x_from is not None and x_to is not None and x_from > x_to:
        raise AreaUnderCurveInputError("x_from must be less than or equal to x_to.")

    y_results: list[AreaUnderCurveYResult] = []
    x_ascending_flags: list[bool] = []
    for y_index in y_indices:
        y_title = data.columns[y_index].title
        pairs: list[tuple[float, float]] = []
        missing_pairs = 0
        non_numeric_pairs = 0
        for row in data.rows:
            x_kind, x_value = classify_cell(cell_at(row, x_index))
            y_kind, y_value = classify_cell(cell_at(row, y_index))
            if (
                x_kind == "value"
                and y_kind == "value"
                and x_value is not None
                and y_value is not None
            ):
                pairs.append((x_value, y_value))
            elif x_kind == "non_numeric" or y_kind == "non_numeric":
                non_numeric_pairs += 1
            else:
                missing_pairs += 1

        selected = [
            pair
            for pair in pairs
            if (x_from is None or pair[0] >= x_from)
            and (x_to is None or pair[0] <= x_to)
        ]
        auc = _auc_from_pairs(
            pairs, baseline, x_from, x_to, interpolate_boundaries, False
        )
        normalized_auc: float | None = None
        if normalize:
            if len(selected) >= 2:
                span = max(p[0] for p in selected) - min(p[0] for p in selected)
                normalized_auc = auc / span if span != 0 else 0.0
            else:
                normalized_auc = 0.0

        ci_lower: float | None = None
        ci_upper: float | None = None
        p_value: float | None = None
        replicates = params.bootstrap_replicates
        if replicates > 0 and len(selected) > 0:
            rng = np.random.default_rng(params.bootstrap_seed)
            replicate_aucs = np.empty(replicates, dtype=float)
            n_full = len(pairs)
            for replicate_index in range(replicates):
                indices = rng.integers(0, n_full, size=n_full)
                boot_pairs = [pairs[i] for i in indices]
                replicate_aucs[replicate_index] = _auc_from_pairs(
                    boot_pairs,
                    baseline,
                    x_from,
                    x_to,
                    interpolate_boundaries,
                    True,
                )
            alpha = 1.0 - params.confidence_level
            ci_lower = float(np.percentile(replicate_aucs, 100.0 * (alpha / 2.0)))
            ci_upper = float(np.percentile(replicate_aucs, 100.0 * (1.0 - alpha / 2.0)))
            observed = abs(auc)
            extreme = np.sum(np.abs(replicate_aucs) >= observed)
            p_value = float((extreme + 1.0) / (replicates + 1.0))

        x_ascending_flags.append(
            all(pairs[i][0] <= pairs[i + 1][0] for i in range(len(pairs) - 1))
        )

        y_results.append(
            AreaUnderCurveYResult(
                column_index=y_index,
                title=y_title,
                n_pairs=len(selected),
                missing_pairs=missing_pairs,
                non_numeric_pairs=non_numeric_pairs,
                auc=auc,
                points=selected,
                auc_ci_lower=ci_lower,
                auc_ci_upper=ci_upper,
                auc_p_value=p_value,
                normalized_auc=normalized_auc,
            )
        )

    checks = [
        AssumptionCheck(
            name="XY table",
            status="passed",
            detail="The table is an XY table with one X column.",
        )
    ]
    if x_ascending_flags and all(x_ascending_flags):
        checks.append(
            AssumptionCheck(
                name="X in ascending order",
                status="passed",
                detail="The paired X values are in ascending order.",
            )
        )
    else:
        checks.append(
            AssumptionCheck(
                name="X in ascending order",
                status="warning",
                detail=(
                    "The paired X values are not in ascending order; "
                    "AUC follows input order."
                ),
            )
        )

    summary_parts = []
    for result in y_results:
        part = (
            f"{result.title}: AUC = {result.auc:.6g} "
            f"(n = {result.n_pairs}, baseline = {baseline:g})"
        )
        if x_from is not None or x_to is not None:
            lo = x_from if x_from is not None else "start"
            hi = x_to if x_to is not None else "end"
            part += f", X range {lo} to {hi}"
        if result.auc_ci_lower is not None and result.auc_ci_upper is not None:
            part += (
                f", {params.confidence_level:.0%} CI "
                f"[{result.auc_ci_lower:.6g}, {result.auc_ci_upper:.6g}]"
            )
        if result.normalized_auc is not None:
            part += f", normalized AUC = {result.normalized_auc:.6g}"
        if result.auc_p_value is not None:
            part += f", p = {result.auc_p_value:.4g}"
        part += "."
        summary_parts.append(part)
    if not (x_ascending_flags and all(x_ascending_flags)):
        msg = (
            "Warning: X values are not in ascending order; "
            "AUC follows input order."
        )
        summary_parts.append(msg)
    summary = " ".join(summary_parts)

    return AreaUnderCurveResult(
        table_id=data.table_id,
        table_name=data.table_name,
        kind=data.kind,
        params=params,
        x_column_index=x_index,
        x_column_title=x_title,
        y_results=y_results,
        checks=checks,
        summary=summary,
    )


__all__ = ["compute_area_under_curve"]
