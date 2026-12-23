"""Pydantic models for nonlinear regression."""

from __future__ import annotations

import math

from pydantic import BaseModel, Field, model_validator

from app.stats.common import AssumptionCheck, ResidualDiagnostics
from app.stats.nonlinear_regression_equations import EQUATIONS, NonlinearEquation


class NonlinearRegressionInputError(ValueError):
    """Raised when a table cannot be used for nonlinear regression."""


class NonlinearParameterBounds(BaseModel):
    """Optional lower and upper bounds for one equation parameter."""

    lower: float | None = Field(default=None, allow_inf_nan=False)
    upper: float | None = Field(default=None, allow_inf_nan=False)

    @model_validator(mode="after")
    def _validate_order(self) -> NonlinearParameterBounds:
        if (
            self.lower is not None
            and self.upper is not None
            and self.lower >= self.upper
        ):
            raise ValueError("The lower bound must be less than the upper bound.")
        return self


def validate_nonlinear_constraints(
    equation: NonlinearEquation,
    fixed_values: dict[str, float] | None,
    bounds: dict[str, NonlinearParameterBounds] | None,
) -> None:
    """Validate parameter names and fixed/bounds consistency."""
    parameters = EQUATIONS[equation].parameters
    expected = set(parameters)
    fixed = fixed_values or {}
    unknown_fixed = sorted(set(fixed) - expected)
    if unknown_fixed:
        raise ValueError(
            "Unknown fixed parameter(s) for the selected equation: "
            + ", ".join(unknown_fixed)
            + ". Allowed: "
            + ", ".join(parameters)
            + "."
        )
    if any(not math.isfinite(value) for value in fixed.values()):
        raise ValueError("Fixed values must be finite numbers.")
    bound_map = bounds or {}
    unknown_bounds = sorted(set(bound_map) - expected)
    if unknown_bounds:
        raise ValueError(
            "Unknown bound parameter(s) for the selected equation: "
            + ", ".join(unknown_bounds)
            + ". Allowed: "
            + ", ".join(parameters)
            + "."
        )
    fixed_with_bounds = sorted(set(fixed) & set(bound_map))
    if fixed_with_bounds:
        raise ValueError(
            "Parameter bounds cannot be set for fixed parameters: "
            + ", ".join(fixed_with_bounds)
            + "."
        )


def validate_initial_values(
    equation: NonlinearEquation,
    initial_values: dict[str, float] | None,
    fixed_values: dict[str, float] | None,
    bounds: dict[str, NonlinearParameterBounds] | None,
) -> None:
    """Validate explicit starting values for the free parameters."""
    if initial_values is None:
        return
    parameters = EQUATIONS[equation].parameters
    fixed = fixed_values or {}
    free = [name for name in parameters if name not in fixed]
    fixed_in_initial = sorted(set(initial_values) & set(fixed))
    if fixed_in_initial:
        raise ValueError(
            "Initial values must be given for free parameters only; remove fixed parameters: "
            + ", ".join(fixed_in_initial)
            + "."
        )
    if set(initial_values) != set(free):
        raise ValueError(
            "Initial values must name every free parameter of the selected equation: "
            + ", ".join(free)
            + "."
        )
    if any(not math.isfinite(value) for value in initial_values.values()):
        raise ValueError("Initial values must be finite numbers.")
    outside: list[str] = []
    for name, value in initial_values.items():
        bound = (bounds or {}).get(name)
        if bound is None:
            continue
        if bound.lower is not None and value < bound.lower:
            outside.append(name)
        elif bound.upper is not None and value > bound.upper:
            outside.append(name)
    if outside:
        raise ValueError(
            "Initial values must be within the parameter bounds for: "
            + ", ".join(sorted(outside))
            + "."
        )


class NonlinearRegressionParams(BaseModel):
    equation: NonlinearEquation = "one_phase_decay"
    confidence_level: float = Field(default=0.95, gt=0.0, lt=1.0)
    alpha: float = Field(default=0.05, gt=0.0, lt=1.0)
    initial_values: dict[str, float] | None = None
    fixed_values: dict[str, float] | None = None
    bounds: dict[str, NonlinearParameterBounds] | None = None

    @model_validator(mode="after")
    def _validate_constraints(self) -> NonlinearRegressionParams:
        validate_nonlinear_constraints(self.equation, self.fixed_values, self.bounds)
        validate_initial_values(
            self.equation, self.initial_values, self.fixed_values, self.bounds
        )
        return self


class NonlinearRegressionColumn(BaseModel):
    title: str
    role: str = "value"


class NonlinearRegressionInput(BaseModel):
    table_id: int
    table_name: str
    kind: str
    columns: list[NonlinearRegressionColumn]
    rows: list[list[str | None]]


class NonlinearParameterResult(BaseModel):
    name: str
    estimate: float | None = None
    standard_error: float | None = None
    t: float | None = None
    p_value: float | None = None
    ci_lower: float | None = None
    ci_upper: float | None = None
    fixed: bool = False


class NonlinearCurvePoint(BaseModel):
    x: float
    y: float


class NonlinearFitResult(BaseModel):
    available: bool
    equation: NonlinearEquation
    equation_label: str
    formula: str
    n: int
    parameter_count: int
    fitted_parameter_count: int
    residual_degrees_of_freedom: int | None = None
    initial_values: dict[str, float] = Field(default_factory=dict)
    parameters: list[NonlinearParameterResult] = Field(default_factory=list)
    r_squared: float | None = None
    adjusted_r_squared: float | None = None
    residual_standard_error: float | None = None
    curve: list[NonlinearCurvePoint] = Field(default_factory=list)
    note: str | None = None


class NonlinearRegressionYResult(BaseModel):
    column_index: int
    title: str
    n_pairs: int
    missing_pairs: int
    non_numeric_pairs: int
    x_title: str
    fit: NonlinearFitResult
    diagnostics: ResidualDiagnostics


class NonlinearRegressionResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: NonlinearRegressionParams
    x_column_index: int
    x_column_title: str
    y_results: list[NonlinearRegressionYResult]
    checks: list[AssumptionCheck]
    summary: str


__all__ = [
    "NonlinearCurvePoint",
    "NonlinearFitResult",
    "NonlinearParameterBounds",
    "NonlinearParameterResult",
    "NonlinearRegressionColumn",
    "NonlinearRegressionInput",
    "NonlinearRegressionInputError",
    "NonlinearRegressionParams",
    "NonlinearRegressionResult",
    "NonlinearRegressionYResult",
    "validate_initial_values",
    "validate_nonlinear_constraints",
]
