"""Pydantic models for Poisson regression on Multiple variables tables."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.stats.common import AssumptionCheck


class PoissonRegressionInputError(ValueError):
    """Raised when a table or selection cannot be used for Poisson regression."""


class PoissonRegressionReferenceLevel(BaseModel):
    column_index: int = Field(ge=0)
    level: str = Field(min_length=1)


class PoissonRegressionParams(BaseModel):
    outcome_column: int = Field(ge=0)
    predictor_columns: list[int] = Field(min_length=1)
    reference_levels: list[PoissonRegressionReferenceLevel] = Field(default_factory=list)
    confidence_level: float = Field(default=0.95, gt=0.0, lt=1.0)
    alpha: float = Field(default=0.05, gt=0.0, lt=1.0)


class PoissonRegressionColumn(BaseModel):
    title: str
    role: str = "value"


class PoissonRegressionInput(BaseModel):
    table_id: int
    table_name: str
    kind: str
    columns: list[PoissonRegressionColumn]
    rows: list[list[str | None]]


class PoissonOutcome(BaseModel):
    column_index: int
    column: str
    min_count: float
    max_count: float


class PoissonPredictor(BaseModel):
    column_index: int
    column: str
    coding: Literal["numeric", "categorical"]
    levels: list[str] = Field(default_factory=list)
    reference_level: str | None = None


class PoissonCoefficient(BaseModel):
    term: str
    column_index: int | None = None
    column: str | None = None
    coding: Literal["numeric", "categorical"] | None = None
    level: str | None = None
    reference_level: str | None = None
    estimate: float
    standard_error: float
    z: float
    p_value: float
    ci_lower: float
    ci_upper: float
    rate_ratio: float
    rr_ci_lower: float
    rr_ci_upper: float


class PoissonOverall(BaseModel):
    statistic: float | None = None
    df: int | None = None
    p_value: float | None = None


class PoissonRegressionResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: PoissonRegressionParams
    outcome: PoissonOutcome
    predictors: list[PoissonPredictor] = Field(default_factory=list)
    available: bool
    note: str | None = None
    n_rows_used: int = 0
    n_rows_excluded: int = 0
    total_count: float = 0.0
    zero_count: int = 0
    residual_degrees_of_freedom: int | None = None
    coefficients: list[PoissonCoefficient] = Field(default_factory=list)
    log_likelihood: float | None = None
    null_log_likelihood: float | None = None
    null_deviance: float | None = None
    residual_deviance: float | None = None
    aic: float | None = None
    mcfadden_r2: float | None = None
    overall: PoissonOverall = Field(default_factory=PoissonOverall)
    checks: list[AssumptionCheck] = Field(default_factory=list)
    summary: str = ""


__all__ = [
    "PoissonCoefficient",
    "PoissonOutcome",
    "PoissonOverall",
    "PoissonPredictor",
    "PoissonRegressionColumn",
    "PoissonRegressionInput",
    "PoissonRegressionInputError",
    "PoissonRegressionParams",
    "PoissonRegressionReferenceLevel",
    "PoissonRegressionResult",
]
