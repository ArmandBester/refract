"""Pydantic models for nonlinear parameter comparison between two datasets."""

from __future__ import annotations

from pydantic import BaseModel, Field, model_validator

from app.stats.common import AssumptionCheck, ResidualDiagnostics
from app.stats.nonlinear_regression_custom import CustomEquation, validate_custom_options
from app.stats.nonlinear_regression_equations import EQUATIONS, NonlinearEquation
from app.stats.nonlinear_regression_models import (
    NonlinearParameterBounds,
    NonlinearParameterResult,
    validate_initial_values,
    validate_nonlinear_constraints,
)


class NonlinearParameterComparisonInputError(ValueError):
    """Raised when a table cannot be used for the parameter comparison."""


class NonlinearParameterComparisonParams(BaseModel):
    equation: NonlinearEquation
    parameter: str
    custom_equation: CustomEquation | None = None
    initial_values: dict[str, float] | None = None
    fixed_values: dict[str, float] | None = None
    bounds: dict[str, NonlinearParameterBounds] | None = None
    confidence_level: float = Field(default=0.95, gt=0.0, lt=1.0)
    alpha: float = Field(default=0.05, gt=0.0, lt=1.0)

    @model_validator(mode="after")
    def _validate_choices(self) -> NonlinearParameterComparisonParams:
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
        allowed = parameters if parameters is not None else EQUATIONS[self.equation].parameters
        if self.parameter not in allowed:
            raise ValueError(
                f"Unknown compared parameter for the selected equation: {self.parameter}. "
                "Allowed: " + ", ".join(allowed) + "."
            )
        if self.fixed_values and self.parameter in self.fixed_values:
            raise ValueError("The compared parameter cannot be fixed.")
        return self


class NonlinearParameterComparisonColumn(BaseModel):
    title: str
    role: str = "value"


class NonlinearParameterComparisonInput(BaseModel):
    table_id: int
    table_name: str
    kind: str
    columns: list[NonlinearParameterComparisonColumn]
    rows: list[list[str | None]]


class NonlinearParameterComparisonFit(BaseModel):
    available: bool
    equation: NonlinearEquation
    equation_label: str
    formula: str
    n: int
    fitted_parameter_count: int
    residual_degrees_of_freedom: int | None = None
    parameters: list[NonlinearParameterResult] = Field(default_factory=list)
    r_squared: float | None = None
    residual_standard_error: float | None = None
    note: str | None = None


class NonlinearParameterComparisonDataset(BaseModel):
    column_index: int
    title: str
    n_pairs: int
    missing_pairs: int
    non_numeric_pairs: int
    fit: NonlinearParameterComparisonFit
    diagnostics: ResidualDiagnostics


class NonlinearParameterComparisonTest(BaseModel):
    available: bool
    estimate_a: float | None = None
    standard_error_a: float | None = None
    df_a: int | None = None
    estimate_b: float | None = None
    standard_error_b: float | None = None
    df_b: int | None = None
    difference: float | None = None
    standard_error_difference: float | None = None
    t: float | None = None
    df: int | None = None
    p_value: float | None = None
    ci_lower: float | None = None
    ci_upper: float | None = None
    note: str | None = None


class NonlinearParameterComparisonResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: NonlinearParameterComparisonParams
    x_column_index: int
    x_column_title: str
    datasets: list[NonlinearParameterComparisonDataset]
    comparison: NonlinearParameterComparisonTest
    checks: list[AssumptionCheck]
    summary: str


__all__ = [
    "NonlinearParameterComparisonColumn",
    "NonlinearParameterComparisonDataset",
    "NonlinearParameterComparisonFit",
    "NonlinearParameterComparisonInput",
    "NonlinearParameterComparisonInputError",
    "NonlinearParameterComparisonParams",
    "NonlinearParameterComparisonResult",
    "NonlinearParameterComparisonTest",
]
