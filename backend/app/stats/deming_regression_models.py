"""Pydantic models for unweighted Deming regression."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.stats.common import AssumptionCheck, ResidualDiagnostics


class DemingRegressionInputError(ValueError):
    """Raised when a table cannot be used for Deming regression."""


class DemingRegressionParams(BaseModel):
    confidence_level: float = Field(default=0.95, gt=0.0, lt=1.0)
    alpha: float = Field(default=0.05, gt=0.0, lt=1.0)
    error_variance_ratio: float = Field(default=1.0, gt=0.0, allow_inf_nan=False)


class DemingRegressionColumn(BaseModel):
    title: str
    role: str = "value"


class DemingRegressionInput(BaseModel):
    table_id: int
    table_name: str
    kind: str
    columns: list[DemingRegressionColumn]
    rows: list[list[str | None]]


class DemingRegressionResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: DemingRegressionParams
    x_column_index: int
    x_column_title: str
    y_column_index: int
    y_column_title: str
    n_pairs: int
    missing_pairs: int
    non_numeric_pairs: int
    available: bool
    confidence_interval_method: Literal["jackknife"] = "jackknife"
    slope: float | None = None
    intercept: float | None = None
    slope_standard_error: float | None = None
    intercept_standard_error: float | None = None
    slope_ci_lower: float | None = None
    slope_ci_upper: float | None = None
    intercept_ci_lower: float | None = None
    intercept_ci_upper: float | None = None
    residual_degrees_of_freedom: int | None = None
    note: str | None = None
    diagnostics: ResidualDiagnostics
    checks: list[AssumptionCheck]
    summary: str


__all__ = [
    "DemingRegressionColumn",
    "DemingRegressionInput",
    "DemingRegressionInputError",
    "DemingRegressionParams",
    "DemingRegressionResult",
]
