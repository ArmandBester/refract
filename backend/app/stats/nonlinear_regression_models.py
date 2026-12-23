"""Pydantic models for nonlinear regression."""

from __future__ import annotations

import math

from pydantic import BaseModel, Field, model_validator

from app.stats.common import AssumptionCheck
from app.stats.nonlinear_regression_equations import EQUATIONS, NonlinearEquation


class NonlinearRegressionInputError(ValueError):
    """Raised when a table cannot be used for nonlinear regression."""


class NonlinearRegressionParams(BaseModel):
    equation: NonlinearEquation = "one_phase_decay"
    confidence_level: float = Field(default=0.95, gt=0.0, lt=1.0)
    alpha: float = Field(default=0.05, gt=0.0, lt=1.0)
    initial_values: dict[str, float] | None = None

    @model_validator(mode="after")
    def _validate_initial_values(self) -> NonlinearRegressionParams:
        if self.initial_values is None:
            return self
        expected = set(EQUATIONS[self.equation].parameters)
        given = set(self.initial_values)
        if given != expected:
            raise ValueError(
                "Initial values must name every parameter of the selected equation: "
                + ", ".join(EQUATIONS[self.equation].parameters)
                + "."
            )
        if any(not math.isfinite(value) for value in self.initial_values.values()):
            raise ValueError("Initial values must be finite numbers.")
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
    residual_degrees_of_freedom: int | None = None
    initial_values: dict[str, float] = Field(default_factory=dict)
    parameters: list[NonlinearParameterResult] = Field(default_factory=list)
    r_squared: float | None = None
    adjusted_r_squared: float | None = None
    residual_standard_error: float | None = None
    residuals: list[float] = Field(default_factory=list)
    curve: list[NonlinearCurvePoint] = Field(default_factory=list)
    note: str | None = None


class NonlinearRegressionDiagnostics(BaseModel):
    shapiro_wilk_statistic: float | None = None
    shapiro_wilk_p_value: float | None = None
    runs: int | None = None
    expected_runs: float | None = None
    runs_z: float | None = None
    runs_p_value: float | None = None
    residuals: list[float] = Field(default_factory=list)


class NonlinearRegressionYResult(BaseModel):
    column_index: int
    title: str
    n_pairs: int
    missing_pairs: int
    non_numeric_pairs: int
    x_title: str
    fit: NonlinearFitResult
    diagnostics: NonlinearRegressionDiagnostics
    notes: list[str] = Field(default_factory=list)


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
    "NonlinearParameterResult",
    "NonlinearRegressionColumn",
    "NonlinearRegressionDiagnostics",
    "NonlinearRegressionInput",
    "NonlinearRegressionInputError",
    "NonlinearRegressionParams",
    "NonlinearRegressionResult",
    "NonlinearRegressionYResult",
]
