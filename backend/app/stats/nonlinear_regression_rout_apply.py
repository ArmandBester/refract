"""Apply ROUT outlier detection to a finished nonlinear fit."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace

import numpy as np

from app.stats.nonlinear_regression_equations import EQUATIONS, evaluate_equation
from app.stats.nonlinear_regression_fit import NonlinearFit, fit_nonlinear
from app.stats.nonlinear_regression_fit_types import unavailable_fit
from app.stats.nonlinear_regression_models import (
    CiMethod,
    NonlinearOutlierPoint,
    NonlinearParameterBounds,
    NonlinearRobustParameter,
    NonlinearRoutResult,
)
from app.stats.nonlinear_regression_rout import robust_nonlinear_fit
from app.stats.nonlinear_regression_weights import domain_out_note
from app.stats.rout_common import outlier_positions, tested_count

ResidualFunction = Callable[[np.ndarray], np.ndarray | None]


@dataclass(frozen=True)
class RoutFitInput:
    fit: NonlinearFit
    xs: np.ndarray
    ys: np.ndarray
    lower: np.ndarray
    upper: np.ndarray
    residual: ResidualFunction
    row_ids: np.ndarray | None
    confidence_level: float
    initial_values: dict[str, float] | None
    bounds: dict[str, NonlinearParameterBounds] | None
    interpolation_y: list[float] | None
    ci_method: CiMethod
    rout_q: float


def _append_note(base: str | None, extra: str) -> str:
    return f"{base} {extra}" if base else extra


def apply_rout(data: RoutFitInput) -> NonlinearFit:
    """Run ROUT, report flagged rows, and refit on kept rows when needed."""
    fit = data.fit
    xs, ys, q = data.xs, data.ys, data.rout_q
    definition = EQUATIONS[fit.equation]
    parameter_names = definition.parameters
    n, fitted_count = fit.n, fit.fitted_parameter_count
    start_echo = fit.initial_values or {}
    fixed = {parameter.name: parameter.estimate for parameter in fit.parameters if parameter.fixed}
    if fitted_count == 0:
        return replace(
            fit,
            note=_append_note(
                fit.note, "ROUT outlier detection requires at least one fitted parameter."
            ),
        )
    free_parameters = [parameter for parameter in fit.parameters if not parameter.fixed]
    free_names = [parameter.name for parameter in free_parameters]
    theta0 = np.asarray([parameter.estimate for parameter in free_parameters], dtype=float)
    robust = robust_nonlinear_fit(data.residual, theta0, data.lower, data.upper, n, fitted_count)
    if not robust.available or robust.rsdr is None:
        return unavailable_fit(
            fit.equation,
            n,
            fit.parameter_count,
            fitted_count,
            robust.note or "ROUT robust fitting is not available.",
            start_echo,
            fit.weighted_out_pairs,
            fit.domain_out_pairs,
        )
    robust_theta = np.asarray(robust.theta, dtype=float)
    robust_free = {name: float(value) for name, value in zip(free_names, robust_theta, strict=True)}
    robust_values = {
        name: fixed[name] if name in fixed else robust_free[name] for name in parameter_names
    }
    predicted = evaluate_equation(fit.equation, xs, robust_values)
    if not bool(np.all(np.isfinite(predicted))):
        return unavailable_fit(
            fit.equation,
            n,
            fit.parameter_count,
            fitted_count,
            "The robust fit did not produce finite results.",
            start_echo,
            fit.weighted_out_pairs,
            fit.domain_out_pairs,
        )
    residuals = ys - predicted
    rout_df = n - fitted_count
    flags, details = outlier_positions(residuals, robust.rsdr, q, rout_df)
    ids = data.row_ids if data.row_ids is not None else np.arange(n)
    points: list[NonlinearOutlierPoint] = []
    outlier_count = 0
    for position in range(n):
        detail = details.get(position)
        is_outlier = bool(flags[position])
        outlier_count += int(is_outlier)
        points.append(
            NonlinearOutlierPoint(
                row_index=int(ids[position]),
                x=float(xs[position]),
                y=float(ys[position]),
                robust_residual=float(residuals[position]),
                tested=detail is not None,
                t_ratio=detail[0] if detail is not None else None,
                p_value=detail[1] if detail is not None else None,
                threshold=detail[2] if detail is not None else None,
                is_outlier=is_outlier,
            )
        )
    rout_result = NonlinearRoutResult(
        q=q,
        df=rout_df,
        rsdr=float(robust.rsdr),
        tested_count=tested_count(n),
        outlier_count=outlier_count,
        kept_n=n - outlier_count,
        robust_parameters=[
            NonlinearRobustParameter(name=name, estimate=float(value))
            for name, value in zip(free_names, robust_theta, strict=True)
        ],
        points=points,
    )
    if outlier_count == 0:
        return replace(
            fit,
            rout=rout_result,
            note=_append_note(
                fit.note, f"ROUT outlier detection at q = {q:g} flagged no outliers."
            ),
        )
    kept_mask = np.asarray([not flag for flag in flags], dtype=bool)
    if int(np.count_nonzero(kept_mask)) < fitted_count + 1:
        return unavailable_fit(
            fit.equation,
            n,
            fit.parameter_count,
            fitted_count,
            f"ROUT flagged {outlier_count} outlier(s); fewer than "
            f"{fitted_count + 1} observations remain after removal.",
            start_echo,
            fit.weighted_out_pairs,
            fit.domain_out_pairs,
        )
    refit = fit_nonlinear(
        xs[kept_mask],
        ys[kept_mask],
        fit.equation,
        data.confidence_level,
        data.initial_values,
        fixed or None,
        data.bounds,
        data.interpolation_y,
        "none",
        data.ci_method,
        "none",
        q,
        None if data.row_ids is None else data.row_ids[kept_mask],
    )
    if not refit.available:
        return refit
    notes = [
        f"ROUT flagged {outlier_count} outlier(s) at q = {q:g} and removed them before refitting."
    ]
    if refit.note:
        notes.append(refit.note)
    if fit.domain_out_pairs > 0:
        notes.append(domain_out_note(fit.domain_out_pairs, fit.equation))
    return replace(
        refit,
        rout=rout_result,
        weighted_out_pairs=fit.weighted_out_pairs,
        domain_out_pairs=fit.domain_out_pairs,
        note=" ".join(notes),
    )


__all__ = ["RoutFitInput", "apply_rout"]
