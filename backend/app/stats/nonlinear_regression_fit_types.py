"""Types and failure helper shared by nonlinear regression fit modules."""

from __future__ import annotations

import math
from dataclasses import dataclass

from app.stats.nonlinear_regression_equations import EQUATIONS, NonlinearEquation
from app.stats.nonlinear_regression_interpolation import InterpolationPoint
from app.stats.nonlinear_regression_models import NonlinearRoutResult
from app.stats.nonlinear_regression_uncertainty import BandPoint, ResidualPoint
from app.stats.nonlinear_regression_weights import domain_out_note, weighted_out_note

CURVE_GRID_POINTS = 100
BOUND_TOLERANCE = 1e-6


@dataclass(frozen=True)
class FittedNonlinearParameter:
    name: str
    estimate: float
    standard_error: float | None = None
    t: float | None = None
    p_value: float | None = None
    ci_lower: float | None = None
    ci_upper: float | None = None
    fixed: bool = False


@dataclass(frozen=True)
class NonlinearFit:
    available: bool
    equation: NonlinearEquation
    equation_label: str
    formula: str
    n: int
    parameter_count: int
    fitted_parameter_count: int
    residual_degrees_of_freedom: int | None = None
    initial_values: dict[str, float] | None = None
    parameters: tuple[FittedNonlinearParameter, ...] = ()
    r_squared: float | None = None
    adjusted_r_squared: float | None = None
    residual_standard_error: float | None = None
    residuals: tuple[float, ...] = ()
    curve: tuple[tuple[float, float], ...] = ()
    confidence_band: tuple[BandPoint, ...] = ()
    prediction_band: tuple[BandPoint, ...] = ()
    rout: NonlinearRoutResult | None = None
    residual_points: tuple[ResidualPoint, ...] = ()
    interpolations: tuple[InterpolationPoint, ...] = ()
    weighted_out_pairs: int = 0
    domain_out_pairs: int = 0
    note: str | None = None


def near_bound(value: float, bound: float) -> bool:
    return math.isfinite(bound) and abs(value - bound) <= BOUND_TOLERANCE * max(1.0, abs(bound))


def unavailable_fit(
    equation: NonlinearEquation,
    n: int,
    parameter_count: int,
    fitted_parameter_count: int,
    note: str,
    initial_values: dict[str, float],
    weighted_out_pairs: int = 0,
    domain_out_pairs: int = 0,
    *,
    label: str | None = None,
    formula: str | None = None,
) -> NonlinearFit:
    if equation == "custom":
        if label is None or formula is None:
            raise ValueError("Custom equation label and formula are required.")
    else:
        definition = EQUATIONS[equation]
        label = definition.label if label is None else label
        formula = definition.formula if formula is None else formula
    if weighted_out_pairs > 0:
        note = f"{note} {weighted_out_note(weighted_out_pairs)}"
    if domain_out_pairs > 0:
        note = f"{note} {domain_out_note(domain_out_pairs, equation)}"
    return NonlinearFit(
        available=False,
        equation=equation,
        equation_label=label,
        formula=formula,
        n=n,
        parameter_count=parameter_count,
        fitted_parameter_count=fitted_parameter_count,
        initial_values=initial_values,
        weighted_out_pairs=weighted_out_pairs,
        domain_out_pairs=domain_out_pairs,
        note=note,
    )


__all__ = [
    "BOUND_TOLERANCE",
    "CURVE_GRID_POINTS",
    "FittedNonlinearParameter",
    "NonlinearFit",
    "near_bound",
    "unavailable_fit",
]
