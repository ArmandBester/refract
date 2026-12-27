"""ROC curve analysis for Column and Grouped tables.

Each group is a chart column or a pooled set of replicate columns. Two groups
are chosen: ``negative_group`` (controls) and ``positive_group`` (cases).
Higher values indicate the positive group, matching ``pROC::roc(...,
direction = "<")``. The curve uses pROC's midpoint thresholds, average
sensitivity ``P(value > threshold | positive)``, and specificity
``P(value <= threshold | negative)``. AUC, its DeLong standard error, and the
DeLong confidence interval follow ``pROC`` (``auc``, ``var``, ``ci.auc(method =
"delong")``). The z test for AUC = 0.5 uses the DeLong standard error.
"""

from __future__ import annotations

import math

import numpy as np
from scipy import stats

from app.stats.common import AssumptionCheck
from app.stats.grouping import parse_pooled_group, resolve_grouped_columns
from app.stats.roc_models import (
    RocColumn,
    RocGroup,
    RocInput,
    RocInputError,
    RocParams,
    RocPoint,
    RocResult,
)


def _resolve_groups(data: RocInput) -> list[tuple[RocGroup, list[float]]]:
    raw: list[tuple[str, tuple[int, ...]]]
    if data.kind == "column":
        raw = [
            (
                column.title.strip() or f"Column {index + 1}",
                (index,),
            )
            for index, column in enumerate(data.columns)
        ]
    elif data.kind == "grouped":
        raw = [
            (group.title, group.column_indices) for group in resolve_grouped_columns(data.columns)
        ]
    else:
        raise RocInputError("ROC analysis is supported for Column and Grouped tables.")
    resolved: list[tuple[RocGroup, list[float]]] = []
    for index, (title, column_indices) in enumerate(raw):
        parsed = parse_pooled_group(data.rows, column_indices)
        group = RocGroup(
            group_index=index,
            title=title,
            column_indices=list(column_indices),
            n=len(parsed.values),
            missing=parsed.missing,
            non_numeric=parsed.non_numeric,
        )
        resolved.append((group, parsed.values))
    return resolved


def _selected_group(
    groups: list[tuple[RocGroup, list[float]]], *, field_name: str, index: int
) -> tuple[RocGroup, list[float]]:
    if index >= len(groups):
        raise RocInputError(
            f"{field_name} = {index} is out of range; this table has {len(groups)} groups."
        )
    return groups[index]


def _roc_points(negative: list[float], positive: list[float]) -> list[RocPoint]:
    n_neg = len(negative)
    n_pos = len(positive)
    distinct = sorted(set(negative) | set(positive))
    points = [RocPoint(threshold=None, sensitivity=1.0, specificity=0.0)]
    for left, right in zip(distinct, distinct[1:], strict=False):
        threshold = (left + right) / 2.0
        sensitivity = sum(1 for value in positive if value > threshold) / n_pos
        specificity = sum(1 for value in negative if value <= threshold) / n_neg
        points.append(
            RocPoint(
                threshold=threshold,
                sensitivity=sensitivity,
                specificity=specificity,
            )
        )
    points.append(RocPoint(threshold=None, sensitivity=0.0, specificity=1.0))
    return points


def _delong(negative: list[float], positive: list[float]) -> tuple[float, float | None]:
    """Return AUC and the DeLong variance (None when a group has fewer than 2 values)."""
    x = np.asarray(positive, dtype=float)
    y = np.asarray(negative, dtype=float)
    psi = (x[:, None] > y[None, :]).astype(float) + 0.5 * (x[:, None] == y[None, :])
    auc = float(psi.mean())
    if len(x) < 2 or len(y) < 2:
        return auc, None
    v10 = psi.mean(axis=1)
    v01 = psi.mean(axis=0)
    variance = float(v10.var(ddof=1) / len(x) + v01.var(ddof=1) / len(y))
    return auc, max(0.0, variance)


def _build_checks(result: RocResult) -> list[AssumptionCheck]:
    non_numeric_groups = [
        f"{group.title} ({group.non_numeric})"
        for group in (result.negative_group, result.positive_group)
        if group.non_numeric > 0
    ]
    if non_numeric_groups:
        checks = [
            AssumptionCheck(
                name="Numeric data",
                status="warning",
                detail=(
                    "Non-numeric or non-finite cells were ignored in: "
                    + ", ".join(non_numeric_groups)
                    + "."
                ),
            )
        ]
    else:
        checks = [
            AssumptionCheck(
                name="Numeric data",
                status="passed",
                detail="Every non-empty cell in the selected groups was numeric and finite.",
            )
        ]
    if result.available:
        checks.append(
            AssumptionCheck(
                name="Both groups have values",
                status="passed",
                detail=(
                    f"The negative group has {result.negative_group.n} value(s) and "
                    f"the positive group has {result.positive_group.n} value(s)."
                ),
            )
        )
    else:
        checks.append(
            AssumptionCheck(
                name="Both groups have values",
                status="warning",
                detail="Both selected groups need at least one numeric value.",
            )
        )
    if result.standard_error is not None:
        checks.append(
            AssumptionCheck(
                name="DeLong standard error",
                status="passed",
                detail="Each group has at least two values for the DeLong standard error.",
            )
        )
    else:
        checks.append(
            AssumptionCheck(
                name="DeLong standard error",
                status="not_applicable",
                detail="The DeLong standard error needs at least two values in each group.",
            )
        )
    checks.append(
        AssumptionCheck(
            name="Independent observations",
            status="not_applicable",
            detail="Observations must be independent; this cannot be verified automatically.",
        )
    )
    return checks


def _build_summary(result: RocResult) -> str:
    if not result.available:
        return (
            "ROC analysis is not available: both selected groups need at least one numeric value."
        )
    parts = [
        f"ROC analysis compared positive group {result.positive_group.title} with "
        f"negative group {result.negative_group.title} (higher values indicate positive).",
        f"AUC = {result.auc:.4f}.",
    ]
    if result.ci_lower is not None and result.ci_upper is not None:
        percent = f"{result.params.confidence_level * 100:.4g}%"
        parts.append(
            f"{percent} DeLong confidence interval {result.ci_lower:.4f} to {result.ci_upper:.4f}."
        )
    else:
        parts.append("The DeLong confidence interval is not available for these groups.")
    if result.p_value is not None and result.z is not None:
        decision = (
            "statistically significant"
            if result.p_value <= result.params.alpha
            else "not statistically significant"
        )
        parts.append(
            f"The test of AUC = 0.5 is {decision} at alpha = {result.params.alpha} "
            f"(z = {result.z:.4f}, p = {result.p_value:.4g})."
        )
    else:
        parts.append("The test of AUC = 0.5 is not available for these groups.")
    if result.notes:
        parts.append(" ".join(result.notes))
    return " ".join(parts)


def compute_roc(data: RocInput, params: RocParams) -> RocResult:
    """Compute the ROC curve, AUC, DeLong CI, and z test on a table snapshot."""
    resolved = _resolve_groups(data)
    if len(resolved) < 2:
        raise RocInputError("At least two groups are required for a ROC analysis.")
    negative_group, negative = _selected_group(
        resolved, field_name="negative_group", index=params.negative_group
    )
    positive_group, positive = _selected_group(
        resolved, field_name="positive_group", index=params.positive_group
    )
    groups = [group for group, _values in resolved]
    notes: list[str] = []
    for group in (negative_group, positive_group):
        if group.non_numeric > 0:
            notes.append(
                f"{group.non_numeric} non-numeric or non-finite cell(s) were ignored "
                f"in group {group.title}."
            )

    available = bool(negative) and bool(positive)
    auc: float | None = None
    standard_error: float | None = None
    ci_lower: float | None = None
    ci_upper: float | None = None
    z: float | None = None
    p_value: float | None = None
    points: list[RocPoint] = []
    if available:
        auc, variance = _delong(negative, positive)
        points = _roc_points(negative, positive)
        if variance is not None:
            standard_error = math.sqrt(variance)
            if standard_error > 0.0:
                critical = float(stats.norm.ppf(1.0 - (1.0 - params.confidence_level) / 2.0))
                ci_lower = max(0.0, auc - critical * standard_error)
                ci_upper = min(1.0, auc + critical * standard_error)
                z = (auc - 0.5) / standard_error
                tail = float(stats.norm.sf(abs(z)))
                p_value = min(1.0, 2.0 * tail)
            else:
                ci_lower = auc
                ci_upper = auc
                notes.append(
                    "The AUC standard error is zero, so the z-test p-value is not available."
                )
        else:
            notes.append("The DeLong standard error needs at least two values in each group.")
    else:
        notes.append("Both selected groups need at least one numeric value.")

    result = RocResult(
        table_id=data.table_id,
        table_name=data.table_name,
        kind=data.kind,
        params=params,
        groups=groups,
        negative_group=negative_group,
        positive_group=positive_group,
        available=available,
        auc=auc,
        standard_error=standard_error,
        ci_lower=ci_lower,
        ci_upper=ci_upper,
        z=z,
        p_value=p_value,
        points=points,
        notes=notes,
        checks=[],
        summary="",
    )
    result.checks = _build_checks(result)
    result.summary = _build_summary(result)
    return result


__all__ = [
    "RocColumn",
    "RocInput",
    "RocInputError",
    "RocParams",
    "RocPoint",
    "RocResult",
    "compute_roc",
]
