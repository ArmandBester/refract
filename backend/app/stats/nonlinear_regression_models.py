"""Pydantic models for nonlinear regression."""

from __future__ import annotations

import math
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

from app.stats.common import AssumptionCheck, ResidualDiagnostics, ResidualPoint
from app.stats.nonlinear_regression_custom import CustomEquation
from app.stats.nonlinear_regression_equations import EQUATIONS, NonlinearEquation
from app.stats.nonlinear_regression_interpolation import MAX_INTERPOLATION_TARGETS
from app.stats.nonlinear_regression_weights import WeightChoice


class NonlinearRegressionInputError(ValueError):
    """Raised when a table cannot be used for nonlinear regression."""


class NonlinearParameterBounds(BaseModel):
    """Optional lower and upper bounds for one equation parameter."""

    lower: float | None = Field(default=None, allow_inf_nan=False)
    upper: float | None = Field(default=None, allow_inf_nan=False)

    @model_validator(mode="after")
    def _validate_order(self) -> NonlinearParameterBounds:
        if self.lower is not None and self.upper is not None and self.lower >= self.upper:
            raise ValueError("The lower bound must be less than the upper bound.")
        return self


def _require_known_parameters(
    kind: str,
    names: set[str],
    parameters: tuple[str, ...],
) -> None:
    unknown = sorted(names - set(parameters))
    if unknown:
        raise ValueError(
            f"Unknown {kind} parameter(s) for the selected equation: "
            + ", ".join(unknown)
            + ". Allowed: "
            + ", ".join(parameters)
            + "."
        )


def _equation_parameters(
    equation: NonlinearEquation,
    parameters: tuple[str, ...] | None,
) -> tuple[str, ...]:
    if parameters is not None:
        return parameters
    if equation == "custom":
        raise ValueError("User-defined equations are not supported for this analysis.")
    return EQUATIONS[equation].parameters


def validate_nonlinear_constraints(
    equation: NonlinearEquation,
    fixed_values: dict[str, float] | None,
    bounds: dict[str, NonlinearParameterBounds] | None,
    parameters: tuple[str, ...] | None = None,
) -> None:
    """Validate parameter names and fixed/bounds consistency."""
    parameters = _equation_parameters(equation, parameters)
    fixed = fixed_values or {}
    _require_known_parameters("fixed", set(fixed), parameters)
    if any(not math.isfinite(value) for value in fixed.values()):
        raise ValueError("Fixed values must be finite numbers.")
    bound_map = bounds or {}
    _require_known_parameters("bound", set(bound_map), parameters)
    fixed_with_bounds = sorted(set(fixed) & set(bound_map))
    if fixed_with_bounds:
        raise ValueError(
            "Parameter bounds cannot be set for fixed parameters: "
            + ", ".join(fixed_with_bounds)
            + "."
        )


def validate_shared_parameters(
    equation: NonlinearEquation,
    shared_parameters: list[str] | None,
    fixed_values: dict[str, float] | None,
    parameters: tuple[str, ...] | None = None,
) -> None:
    """Validate shared parameter names and fixed/shared conflicts."""
    if shared_parameters is None:
        return
    if len(set(shared_parameters)) != len(shared_parameters):
        raise ValueError("Shared parameters must not contain duplicates.")
    parameters = _equation_parameters(equation, parameters)
    _require_known_parameters("shared", set(shared_parameters), parameters)
    fixed_with_shared = sorted(set(shared_parameters) & set(fixed_values or {}))
    if fixed_with_shared:
        raise ValueError("Fixed parameters cannot be shared: " + ", ".join(fixed_with_shared) + ".")


def validate_interpolation_targets(targets: list[float] | None) -> None:
    """Validate explicit target Y values for interpolation."""
    if targets is None:
        return
    if len(targets) > MAX_INTERPOLATION_TARGETS:
        raise ValueError(
            f"interpolation_y must contain at most {MAX_INTERPOLATION_TARGETS} values."
        )
    if any(not math.isfinite(value) for value in targets):
        raise ValueError("interpolation_y values must be finite numbers.")


def validate_initial_values(
    equation: NonlinearEquation,
    initial_values: dict[str, float] | None,
    fixed_values: dict[str, float] | None,
    bounds: dict[str, NonlinearParameterBounds] | None,
    parameters: tuple[str, ...] | None = None,
) -> None:
    """Validate explicit starting values for the free parameters."""
    if initial_values is None:
        return
    parameters = _equation_parameters(equation, parameters)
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


CiMethod = Literal["wald", "profile"]
RobustMethod = Literal["none", "rout"]


class NonlinearRegressionParams(BaseModel):
    equation: NonlinearEquation = "one_phase_decay"
    confidence_level: float = Field(default=0.95, gt=0.0, lt=1.0)
    alpha: float = Field(default=0.05, gt=0.0, lt=1.0)
    initial_values: dict[str, float] | None = None
    fixed_values: dict[str, float] | None = None
    bounds: dict[str, NonlinearParameterBounds] | None = None
    shared_parameters: list[str] | None = None
    interpolation_y: list[float] | None = None
    weight_by: WeightChoice = "none"
    ci_method: CiMethod = "wald"
    robust_method: RobustMethod = "none"
    rout_q: float = Field(default=0.01, gt=0.0, lt=1.0)
    custom_equation: CustomEquation | None = None

    @model_validator(mode="after")
    def _validate_constraints(self) -> NonlinearRegressionParams:
        parameters: tuple[str, ...] | None = None
        if self.equation == "custom":
            if self.custom_equation is None:
                raise ValueError("custom_equation is required when equation is custom.")
            parameters = tuple(self.custom_equation.parameters)
            if self.ci_method == "profile":
                raise ValueError(
                    "Profile confidence intervals are not supported for custom equations."
                )
            if self.robust_method == "rout":
                raise ValueError("ROUT robust fitting is not supported for custom equations.")
            if self.interpolation_y:
                raise ValueError("Interpolation is not supported for custom equations.")
            if self.shared_parameters:
                raise ValueError("Shared parameters are not supported for custom equations.")
            fixed = self.fixed_values or {}
            free_count = sum(name not in fixed for name in parameters)
            if free_count > 0 and self.initial_values is None:
                raise ValueError(
                    "Custom equations require initial values for every free parameter."
                )
        elif self.custom_equation is not None:
            raise ValueError('custom_equation can only be used when equation is "custom".')
        validate_interpolation_targets(self.interpolation_y)
        validate_nonlinear_constraints(self.equation, self.fixed_values, self.bounds, parameters)
        validate_shared_parameters(
            self.equation, self.shared_parameters, self.fixed_values, parameters
        )
        validate_initial_values(
            self.equation, self.initial_values, self.fixed_values, self.bounds, parameters
        )
        if self.robust_method == "rout":
            if self.weight_by != "none":
                raise ValueError(
                    'ROUT robust fitting is not supported with weighting; set weight_by to "none".'
                )
            if self.shared_parameters:
                raise ValueError("ROUT robust fitting is not supported with shared parameters.")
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


class NonlinearBandPoint(BaseModel):
    x: float
    lower: float
    upper: float


class NonlinearRobustParameter(BaseModel):
    name: str
    estimate: float


class NonlinearOutlierPoint(BaseModel):
    row_index: int
    x: float
    y: float
    robust_residual: float
    tested: bool
    t_ratio: float | None = None
    p_value: float | None = None
    threshold: float | None = None
    is_outlier: bool


class NonlinearRoutResult(BaseModel):
    q: float
    df: int
    rsdr: float
    tested_count: int
    outlier_count: int
    kept_n: int
    robust_parameters: list[NonlinearRobustParameter]
    points: list[NonlinearOutlierPoint]


NonlinearResidualPoint = ResidualPoint


class NonlinearInterpolationResult(BaseModel):
    target_y: float
    x: float
    ci_lower: float | None = None
    ci_upper: float | None = None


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
    confidence_band: list[NonlinearBandPoint] = Field(default_factory=list)
    prediction_band: list[NonlinearBandPoint] = Field(default_factory=list)
    rout: NonlinearRoutResult | None = None
    residual_points: list[NonlinearResidualPoint] = Field(default_factory=list)
    interpolations: list[NonlinearInterpolationResult] = Field(default_factory=list)
    domain_out_pairs: int = 0
    note: str | None = None


class NonlinearRegressionYResult(BaseModel):
    column_index: int
    title: str
    n_pairs: int
    missing_pairs: int
    non_numeric_pairs: int
    weighted_out_pairs: int = 0
    domain_out_pairs: int = 0
    x_title: str
    fit: NonlinearFitResult
    diagnostics: ResidualDiagnostics


class NonlinearGlobalFitResult(BaseModel):
    available: bool
    equation: NonlinearEquation
    equation_label: str
    formula: str
    n: int
    y_count: int
    parameter_count: int
    fitted_parameter_count: int
    residual_degrees_of_freedom: int | None = None
    initial_values: dict[str, float] = Field(default_factory=dict)
    parameters: list[NonlinearParameterResult] = Field(default_factory=list)
    r_squared: float | None = None
    adjusted_r_squared: float | None = None
    residual_standard_error: float | None = None
    note: str | None = None


class NonlinearGlobalYResult(BaseModel):
    column_index: int
    title: str
    n_pairs: int
    missing_pairs: int
    non_numeric_pairs: int
    weighted_out_pairs: int = 0
    domain_out_pairs: int = 0
    x_title: str
    initial_values: dict[str, float] = Field(default_factory=dict)
    parameters: list[NonlinearParameterResult] = Field(default_factory=list)
    r_squared: float | None = None
    curve: list[NonlinearCurvePoint] = Field(default_factory=list)
    confidence_band: list[NonlinearBandPoint] = Field(default_factory=list)
    prediction_band: list[NonlinearBandPoint] = Field(default_factory=list)
    residual_points: list[NonlinearResidualPoint] = Field(default_factory=list)
    interpolations: list[NonlinearInterpolationResult] = Field(default_factory=list)
    diagnostics: ResidualDiagnostics


class NonlinearRegressionResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: NonlinearRegressionParams
    x_column_index: int
    x_column_title: str
    y_results: list[NonlinearRegressionYResult] = Field(default_factory=list)
    global_fit: NonlinearGlobalFitResult | None = None
    global_y_results: list[NonlinearGlobalYResult] = Field(default_factory=list)
    checks: list[AssumptionCheck]
    summary: str
    global_plot: dict[str, Any] | None = None
    residual_plot: dict[str, Any] | None = None


__all__ = [
    "CiMethod",
    "NonlinearBandPoint",
    "NonlinearCurvePoint",
    "NonlinearFitResult",
    "NonlinearGlobalFitResult",
    "NonlinearGlobalYResult",
    "NonlinearInterpolationResult",
    "NonlinearOutlierPoint",
    "NonlinearParameterBounds",
    "NonlinearParameterResult",
    "NonlinearResidualPoint",
    "NonlinearRegressionColumn",
    "NonlinearRegressionInput",
    "NonlinearRegressionInputError",
    "NonlinearRegressionParams",
    "NonlinearRegressionResult",
    "NonlinearRegressionYResult",
    "NonlinearRobustParameter",
    "NonlinearRoutResult",
    "RobustMethod",
    "validate_initial_values",
    "validate_interpolation_targets",
    "validate_nonlinear_constraints",
    "validate_shared_parameters",
]
