"""Pydantic models for global nonlinear model comparison."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field, model_validator

from app.stats.common import AssumptionCheck, ResidualDiagnostics
from app.stats.nonlinear_model_comparison_models import (
    NestedRelation,
    NonlinearAiccComparison,
    NonlinearNestedFResult,
)
from app.stats.nonlinear_regression_custom import CustomEquation, validate_custom_options
from app.stats.nonlinear_regression_equations import EQUATIONS, NonlinearEquation
from app.stats.nonlinear_regression_models import (
    NonlinearCurvePoint,
    NonlinearParameterBounds,
    NonlinearParameterResult,
    NonlinearResidualPoint,
    validate_initial_values,
    validate_nonlinear_constraints,
    validate_shared_parameters,
)
from app.stats.nonlinear_regression_models import (
    NonlinearRegressionInputError as GlobalNonlinearModelComparisonInputError,
)
from app.stats.nonlinear_regression_weights import WeightChoice


class GlobalNonlinearModelSpec(BaseModel):
    """One explicit global model specification shared across Y columns."""

    equation: NonlinearEquation
    shared_parameters: list[str]
    initial_values: dict[str, float] | None = None
    fixed_values: dict[str, float] | None = None
    bounds: dict[str, NonlinearParameterBounds] | None = None
    custom_equation: CustomEquation | None = None

    @model_validator(mode="after")
    def _validate_model(self) -> GlobalNonlinearModelSpec:
        parameters = validate_custom_options(
            self.equation,
            self.custom_equation,
            self.initial_values,
            self.fixed_values,
        )
        validate_nonlinear_constraints(self.equation, self.fixed_values, self.bounds, parameters)
        validate_shared_parameters(
            self.equation, self.shared_parameters, self.fixed_values, parameters
        )
        validate_initial_values(
            self.equation,
            self.initial_values,
            self.fixed_values,
            self.bounds,
            parameters,
        )
        return self


def global_fitted_parameter_count(spec: GlobalNonlinearModelSpec, y_count: int) -> int:
    """Return pooled fitted parameter count across all Y columns."""
    parameters = (
        spec.custom_equation.parameters
        if spec.custom_equation is not None
        else EQUATIONS[spec.equation].parameters
    )
    fixed = set(spec.fixed_values or {})
    shared = set(spec.shared_parameters)
    free = [name for name in parameters if name not in fixed]
    shared_count = sum(name in shared for name in free)
    return shared_count + (len(free) - shared_count) * y_count


class GlobalNonlinearModelComparisonParams(BaseModel):
    model_a: GlobalNonlinearModelSpec
    model_b: GlobalNonlinearModelSpec
    nested: NestedRelation = "none"
    weight_by: WeightChoice = "none"
    confidence_level: float = Field(default=0.95, gt=0.0, lt=1.0)
    alpha: float = Field(default=0.05, gt=0.0, lt=1.0)


class GlobalComparisonYResult(BaseModel):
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
    curve: list[NonlinearCurvePoint] = Field(default_factory=list)
    residual_points: list[NonlinearResidualPoint] = Field(default_factory=list)
    r_squared: float | None = None
    diagnostics: ResidualDiagnostics


class GlobalComparisonFitResult(BaseModel):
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
    rss: float | None = None
    r_squared: float | None = None
    adjusted_r_squared: float | None = None
    residual_standard_error: float | None = None
    aic: float | None = None
    aicc: float | None = None
    note: str | None = None
    y_results: list[GlobalComparisonYResult] = Field(default_factory=list)


class GlobalComparisonObservedSeries(BaseModel):
    column_index: int
    title: str
    points: list[NonlinearCurvePoint] = Field(default_factory=list)


class GlobalNonlinearModelComparisonResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: GlobalNonlinearModelComparisonParams
    x_column_index: int
    x_column_title: str
    observations: list[GlobalComparisonObservedSeries] = Field(default_factory=list)
    model_a: GlobalComparisonFitResult
    model_b: GlobalComparisonFitResult
    aicc_comparison: NonlinearAiccComparison
    extra_sum_of_squares_f: NonlinearNestedFResult
    checks: list[AssumptionCheck]
    summary: str
    plot: dict[str, Any] | None = None
    residual_plot: dict[str, Any] | None = None


__all__ = [
    "GlobalComparisonFitResult",
    "GlobalComparisonObservedSeries",
    "GlobalComparisonYResult",
    "GlobalNonlinearModelComparisonInputError",
    "GlobalNonlinearModelComparisonParams",
    "GlobalNonlinearModelComparisonResult",
    "GlobalNonlinearModelSpec",
    "global_fitted_parameter_count",
]
