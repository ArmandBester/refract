"""Pydantic models for simple linear regression and correlation."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.stats.common import AssumptionCheck

Alternative = Literal["two-sided"]


class SimpleLinearRegressionInputError(ValueError):
    """Raised when a table cannot be used for simple linear regression."""


class SimpleLinearRegressionParams(BaseModel):
    confidence_level: float = Field(default=0.95, gt=0.0, lt=1.0)


class SimpleLinearRegressionColumn(BaseModel):
    title: str
    role: str = "value"


class SimpleLinearRegressionInput(BaseModel):
    table_id: int
    table_name: str
    kind: str
    columns: list[SimpleLinearRegressionColumn]
    rows: list[list[str | None]]


class CorrelationResult(BaseModel):
    n: int
    pearson_r: float | None = None
    pearson_p_value: float | None = None
    pearson_ci_lower: float | None = None
    pearson_ci_upper: float | None = None
    spearman_rho: float | None = None
    spearman_p_value: float | None = None
    note: str | None = None


class RegressionResult(BaseModel):
    available: bool
    n: int
    slope: float | None = None
    intercept: float | None = None
    slope_standard_error: float | None = None
    intercept_standard_error: float | None = None
    slope_t: float | None = None
    slope_p_value: float | None = None
    intercept_t: float | None = None
    intercept_p_value: float | None = None
    slope_ci_lower: float | None = None
    slope_ci_upper: float | None = None
    intercept_ci_lower: float | None = None
    intercept_ci_upper: float | None = None
    r_squared: float | None = None
    adjusted_r_squared: float | None = None
    residual_standard_error: float | None = None
    f_statistic: float | None = None
    f_p_value: float | None = None
    residual_degrees_of_freedom: int | None = None
    note: str | None = None


class ResidualDiagnostics(BaseModel):
    shapiro_wilk_statistic: float | None = None
    shapiro_wilk_p_value: float | None = None
    runs: int | None = None
    expected_runs: float | None = None
    runs_z: float | None = None
    runs_p_value: float | None = None
    residuals: list[float] = Field(default_factory=list)


class SimpleLinearRegressionYResult(BaseModel):
    column_index: int
    title: str
    n_pairs: int
    missing_pairs: int
    non_numeric_pairs: int
    x_title: str
    correlation: CorrelationResult
    regression: RegressionResult
    diagnostics: ResidualDiagnostics
    notes: list[str] = Field(default_factory=list)


class SimpleLinearRegressionResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: SimpleLinearRegressionParams
    x_column_index: int
    x_column_title: str
    y_results: list[SimpleLinearRegressionYResult]
    checks: list[AssumptionCheck]
    summary: str


__all__ = [
    "Alternative",
    "CorrelationResult",
    "RegressionResult",
    "ResidualDiagnostics",
    "SimpleLinearRegressionColumn",
    "SimpleLinearRegressionInput",
    "SimpleLinearRegressionInputError",
    "SimpleLinearRegressionParams",
    "SimpleLinearRegressionResult",
    "SimpleLinearRegressionYResult",
]
