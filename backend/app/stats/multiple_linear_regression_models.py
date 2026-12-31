"""Pydantic models for multiple linear regression."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from app.stats.common import AssumptionCheck


class MultipleLinearRegressionInputError(ValueError):
    """Raised when a table cannot be used for multiple linear regression."""


class MultipleLinearRegressionParams(BaseModel):
    confidence_level: float = Field(default=0.95, gt=0.0, lt=1.0)
    alpha: float = Field(default=0.05, gt=0.0, lt=1.0)
    refit_omitting_flagged: bool = False
    refit_max_rounds: int = Field(default=5, ge=1, le=10)


class MultipleLinearRegressionColumn(BaseModel):
    title: str
    role: str = "value"


class MultipleLinearRegressionInput(BaseModel):
    table_id: int
    table_name: str
    kind: str
    columns: list[MultipleLinearRegressionColumn]
    rows: list[list[str | None]]


class CoefficientResult(BaseModel):
    term: str
    estimate: float | None = None
    standard_error: float | None = None
    t: float | None = None
    p_value: float | None = None
    ci_lower: float | None = None
    ci_upper: float | None = None
    vif: float | None = None


class MultipleLinearRegressionFitResult(BaseModel):
    available: bool
    n: int
    predictor_count: int
    residual_degrees_of_freedom: int | None = None
    r_squared: float | None = None
    adjusted_r_squared: float | None = None
    residual_standard_error: float | None = None
    f_statistic: float | None = None
    f_p_value: float | None = None
    vif_threshold: float | None = None
    coefficients: list[CoefficientResult] = Field(default_factory=list)
    note: str | None = None


class MultipleLinearRegressionDiagnostics(BaseModel):
    shapiro_wilk_statistic: float | None = None
    shapiro_wilk_p_value: float | None = None
    runs: int | None = None
    expected_runs: float | None = None
    runs_z: float | None = None
    runs_p_value: float | None = None
    residuals: list[float] = Field(default_factory=list)


class MultipleLinearResidualPoint(BaseModel):
    fitted: float
    leverage: float
    residual: float
    standardized_residual: float | None = None
    cooks_distance: float | None = None
    standardized_residual_flagged: bool = False
    cooks_distance_flagged: bool = False
    leverage_flagged: bool = False


class MultipleLinearInfluenceDiagnostics(BaseModel):
    available: bool
    standardized_residual_threshold: float | None = None
    cooks_distance_threshold: float | None = None
    leverage_threshold: float | None = None
    note: str | None = None


class MultipleLinearRegressionYResult(BaseModel):
    column_index: int
    title: str
    n_rows: int
    missing_rows: int
    non_numeric_rows: int
    regression: MultipleLinearRegressionFitResult
    diagnostics: MultipleLinearRegressionDiagnostics
    influence: MultipleLinearInfluenceDiagnostics
    residual_points: list[MultipleLinearResidualPoint] = Field(default_factory=list)
    refit_omitted_indices: list[int] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
    refit_regression: MultipleLinearRegressionFitResult | None = None
    refit_influence: MultipleLinearInfluenceDiagnostics | None = None


class MultipleLinearRegressionResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: MultipleLinearRegressionParams
    x_column_indices: list[int]
    x_column_titles: list[str]
    y_results: list[MultipleLinearRegressionYResult]
    checks: list[AssumptionCheck]
    summary: str
    residual_plot: dict[str, Any] | None = None


__all__ = [
    "CoefficientResult",
    "MultipleLinearRegressionColumn",
    "MultipleLinearRegressionDiagnostics",
    "MultipleLinearRegressionFitResult",
    "MultipleLinearRegressionInput",
    "MultipleLinearRegressionInputError",
    "MultipleLinearInfluenceDiagnostics",
    "MultipleLinearRegressionParams",
    "MultipleLinearResidualPoint",
    "MultipleLinearRegressionResult",
    "MultipleLinearRegressionYResult",
]
