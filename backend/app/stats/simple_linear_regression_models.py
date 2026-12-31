"""Pydantic models for simple linear regression and correlation."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from app.stats.common import AssumptionCheck, ResidualDiagnostics, ResidualPoint


class SimpleLinearRegressionInputError(ValueError):
    """Raised when a table cannot be used for simple linear regression."""


class SimpleLinearRegressionParams(BaseModel):
    confidence_level: float = Field(default=0.95, gt=0.0, lt=1.0)
    alpha: float = Field(default=0.05, gt=0.0, lt=1.0)
    predict_x: float | None = Field(default=None, allow_inf_nan=False)
    refit_omitting_flagged: bool = False
    refit_max_rounds: int = Field(default=5, ge=1, le=10)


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


class InfluencePoint(BaseModel):
    standardized_residual: float | None = None
    leverage: float
    cooks_distance: float | None = None
    standardized_residual_flagged: bool = False
    cooks_distance_flagged: bool = False
    leverage_flagged: bool = False


class InfluenceDiagnostics(BaseModel):
    available: bool
    points: list[InfluencePoint] = Field(default_factory=list)
    standardized_residual_threshold: float | None = None
    cooks_distance_threshold: float | None = None
    leverage_threshold: float | None = None
    note: str | None = None


class LackOfFitResult(BaseModel):
    available: bool
    distinct_x: int | None = None
    pure_error_ss: float | None = None
    pure_error_df: int | None = None
    pure_error_mean_square: float | None = None
    lack_of_fit_ss: float | None = None
    lack_of_fit_df: int | None = None
    lack_of_fit_mean_square: float | None = None
    f_statistic: float | None = None
    p_value: float | None = None
    note: str | None = None


class PredictionResult(BaseModel):
    available: bool
    x: float
    fitted: float | None = None
    confidence_lower: float | None = None
    confidence_upper: float | None = None
    prediction_lower: float | None = None
    prediction_upper: float | None = None
    note: str | None = None


class SimpleLinearRegressionYResult(BaseModel):
    column_index: int
    title: str
    n_pairs: int
    missing_pairs: int
    non_numeric_pairs: int
    x_title: str
    correlation: CorrelationResult
    regression: RegressionResult
    lack_of_fit: LackOfFitResult
    prediction: PredictionResult | None = None
    diagnostics: ResidualDiagnostics
    influence: InfluenceDiagnostics
    residual_points: list[ResidualPoint] = Field(default_factory=list)
    refit_omitted_indices: list[int] = Field(default_factory=list)
    refit_regression: RegressionResult | None = None
    refit_influence: InfluenceDiagnostics | None = None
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
    residual_plot: dict[str, Any] | None = None


__all__ = [
    "CorrelationResult",
    "InfluenceDiagnostics",
    "InfluencePoint",
    "LackOfFitResult",
    "PredictionResult",
    "RegressionResult",
    "ResidualDiagnostics",
    "SimpleLinearRegressionColumn",
    "SimpleLinearRegressionInput",
    "SimpleLinearRegressionInputError",
    "SimpleLinearRegressionParams",
    "SimpleLinearRegressionResult",
    "SimpleLinearRegressionYResult",
]
