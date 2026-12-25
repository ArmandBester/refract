"""Pydantic models for nonlinear model comparison."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

from app.stats.common import AssumptionCheck
from app.stats.nonlinear_regression_custom import CustomEquation, validate_custom_options
from app.stats.nonlinear_regression_equations import EQUATIONS, NonlinearEquation
from app.stats.nonlinear_regression_models import (
    NonlinearCurvePoint,
    NonlinearParameterBounds,
    NonlinearParameterResult,
    NonlinearResidualPoint,
    validate_initial_values,
    validate_nonlinear_constraints,
)
from app.stats.nonlinear_regression_models import (
    NonlinearRegressionInputError as NonlinearModelComparisonInputError,
)
from app.stats.nonlinear_regression_weights import WeightChoice

NestedRelation = Literal["none", "a_in_b", "b_in_a"]
PreferredModel = Literal["a", "b", "tie"]


class NonlinearModelSpec(BaseModel):
    """One explicit model specification for model comparison."""

    equation: NonlinearEquation
    initial_values: dict[str, float] | None = None
    fixed_values: dict[str, float] | None = None
    bounds: dict[str, NonlinearParameterBounds] | None = None
    custom_equation: CustomEquation | None = None

    @model_validator(mode="after")
    def _validate_model(self) -> NonlinearModelSpec:
        parameters = validate_custom_options(
            self.equation,
            self.custom_equation,
            self.initial_values,
            self.fixed_values,
        )
        validate_nonlinear_constraints(self.equation, self.fixed_values, self.bounds, parameters)
        validate_initial_values(
            self.equation,
            self.initial_values,
            self.fixed_values,
            self.bounds,
            parameters,
        )
        return self

    @property
    def fitted_parameter_count(self) -> int:
        parameters = validate_custom_options(
            self.equation,
            self.custom_equation,
            self.initial_values,
            self.fixed_values,
        )
        if parameters is None:
            parameters = EQUATIONS[self.equation].parameters
        return len(parameters) - len(self.fixed_values or {})


class NonlinearModelComparisonParams(BaseModel):
    model_a: NonlinearModelSpec
    model_b: NonlinearModelSpec
    nested: NestedRelation = "none"
    weight_by: WeightChoice = "none"
    confidence_level: float = Field(default=0.95, gt=0.0, lt=1.0)
    alpha: float = Field(default=0.05, gt=0.0, lt=1.0)

    @model_validator(mode="after")
    def _validate_nested_counts(self) -> NonlinearModelComparisonParams:
        a_count = self.model_a.fitted_parameter_count
        b_count = self.model_b.fitted_parameter_count
        if self.nested == "a_in_b" and a_count >= b_count:
            raise ValueError(
                "Model A nested in model B requires model A to have fewer fitted "
                "parameters than model B."
            )
        if self.nested == "b_in_a" and b_count >= a_count:
            raise ValueError(
                "Model B nested in model A requires model B to have fewer fitted "
                "parameters than model A."
            )
        return self


class NonlinearModelComparisonFit(BaseModel):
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
    curve: list[NonlinearCurvePoint] = Field(default_factory=list)
    residual_points: list[NonlinearResidualPoint] = Field(default_factory=list)
    rss: float | None = None
    r_squared: float | None = None
    adjusted_r_squared: float | None = None
    residual_standard_error: float | None = None
    aic: float | None = None
    aicc: float | None = None
    note: str | None = None


class NonlinearAiccComparison(BaseModel):
    available: bool
    delta_aicc_a: float | None = None
    delta_aicc_b: float | None = None
    akaike_weight_a: float | None = None
    akaike_weight_b: float | None = None
    preferred: PreferredModel | None = None
    note: str | None = None


class NonlinearNestedFResult(BaseModel):
    available: bool
    f: float | None = None
    df_numerator: int | None = None
    df_denominator: int | None = None
    p_value: float | None = None
    note: str | None = None


class NonlinearModelComparisonYResult(BaseModel):
    column_index: int
    title: str
    n_pairs: int
    missing_pairs: int
    non_numeric_pairs: int
    weighted_out_pairs: int = 0
    domain_out_pairs: int = 0
    x_title: str
    observations: list[NonlinearCurvePoint] = Field(default_factory=list)
    model_a: NonlinearModelComparisonFit
    model_b: NonlinearModelComparisonFit
    aicc_comparison: NonlinearAiccComparison
    extra_sum_of_squares_f: NonlinearNestedFResult


class NonlinearModelComparisonResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: NonlinearModelComparisonParams
    x_column_index: int
    x_column_title: str
    y_results: list[NonlinearModelComparisonYResult] = Field(default_factory=list)
    checks: list[AssumptionCheck]
    summary: str
    plot: dict[str, Any] | None = None
    residual_plot: dict[str, Any] | None = None


__all__ = [
    "NestedRelation",
    "NonlinearAiccComparison",
    "NonlinearModelComparisonFit",
    "NonlinearModelComparisonInputError",
    "NonlinearModelComparisonParams",
    "NonlinearModelComparisonResult",
    "NonlinearModelComparisonYResult",
    "NonlinearModelSpec",
    "NonlinearNestedFResult",
    "PreferredModel",
]
