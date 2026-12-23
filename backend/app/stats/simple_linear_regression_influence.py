"""Outlier and influence diagnostics for simple linear regression."""

from __future__ import annotations

import math

import numpy as np
from scipy import stats

from app.stats.simple_linear_regression_fit import LinearFit, leverage_at
from app.stats.simple_linear_regression_models import (
    InfluenceDiagnostics,
    InfluencePoint,
)

# A common textbook screening rule for standardized residuals.
STANDARDIZED_RESIDUAL_THRESHOLD = 2.0
# Base R influence.measures flags Cook's distance when
# F(cook.d; k, n - k) > 0.5, with k = 2 coefficients for simple regression.
COOKS_DISTANCE_PROBABILITY = 0.5


def compute_influence_diagnostics(
    fit: LinearFit | None,
    xs: np.ndarray,
    reg_note: str | None,
) -> InfluenceDiagnostics:
    if fit is None:
        return InfluenceDiagnostics(
            available=False,
            note=reg_note or "Regression is not available.",
        )
    cooks_threshold = float(
        stats.f.ppf(COOKS_DISTANCE_PROBABILITY, 2, fit.df)
    )
    zero_residual_variance = fit.residual_var <= 0
    unit_leverage = False
    points: list[InfluencePoint] = []
    standardized_flagged: list[int] = []
    cooks_flagged: list[int] = []
    for index, (x, residual) in enumerate(
        zip(xs, fit.residuals, strict=True), start=1
    ):
        h = leverage_at(fit, float(x))
        standardized = None
        cooks = None
        if not zero_residual_variance and h < 1.0:
            standardized = residual / math.sqrt(fit.residual_var * (1.0 - h))
            cooks = standardized * standardized * h / (2.0 * (1.0 - h))
        elif h >= 1.0:
            unit_leverage = True
        standardized_is_flagged = (
            standardized is not None
            and abs(standardized) > STANDARDIZED_RESIDUAL_THRESHOLD
        )
        cooks_is_flagged = cooks is not None and cooks > cooks_threshold
        if standardized_is_flagged:
            standardized_flagged.append(index)
        if cooks_is_flagged:
            cooks_flagged.append(index)
        points.append(
            InfluencePoint(
                standardized_residual=standardized,
                leverage=h,
                cooks_distance=cooks,
                standardized_residual_flagged=standardized_is_flagged,
                cooks_distance_flagged=cooks_is_flagged,
            )
        )
    note_parts: list[str] = []
    if zero_residual_variance:
        note_parts.append(
            "Residual standard error is zero; standardized residuals and "
            "Cook's distance are undefined."
        )
    elif unit_leverage:
        note_parts.append(
            "A point has leverage 1; its standardized residual and Cook's "
            "distance are undefined."
        )
    note_parts.append(
        f"Pairs are flagged when |standardized residual| > "
        f"{STANDARDIZED_RESIDUAL_THRESHOLD:g} or Cook's distance > "
        f"{cooks_threshold:.4g} (Cook's threshold = F(0.5; 2, n - 2) from "
        f"R influence.measures)."
    )
    flagged_parts: list[str] = []
    if standardized_flagged:
        flagged_parts.append(
            "standardized residual "
            + ", ".join(str(index) for index in standardized_flagged)
        )
    if cooks_flagged:
        flagged_parts.append(
            "Cook's distance "
            + ", ".join(str(index) for index in cooks_flagged)
        )
    if flagged_parts:
        note_parts.append("Flagged pairs: " + "; ".join(flagged_parts) + ".")
    else:
        note_parts.append("No pairs are flagged.")
    return InfluenceDiagnostics(
        available=True,
        points=points,
        standardized_residual_threshold=STANDARDIZED_RESIDUAL_THRESHOLD,
        cooks_distance_threshold=cooks_threshold,
        note=" ".join(note_parts),
    )


__all__ = [
    "COOKS_DISTANCE_PROBABILITY",
    "STANDARDIZED_RESIDUAL_THRESHOLD",
    "compute_influence_diagnostics",
]
