"""Pydantic models for logistic regression on Multiple variables tables."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.stats.common import AssumptionCheck


class LogisticRegressionInputError(ValueError):
    """Raised when a table or selection cannot be used for logistic regression."""


class LogisticRegressionReferenceLevel(BaseModel):
    column_index: int = Field(ge=0)
    level: str = Field(min_length=1)


class LogisticRegressionParams(BaseModel):
    outcome_column: int = Field(ge=0)
    predictor_columns: list[int] = Field(min_length=1)
    reference_levels: list[LogisticRegressionReferenceLevel] = Field(default_factory=list)
    confidence_level: float = Field(default=0.95, gt=0.0, lt=1.0)
    alpha: float = Field(default=0.05, gt=0.0, lt=1.0)


class LogisticRegressionColumn(BaseModel):
    title: str
    role: str = "value"


class LogisticRegressionInput(BaseModel):
    table_id: int
    table_name: str
    kind: str
    columns: list[LogisticRegressionColumn]
    rows: list[list[str | None]]


class LogisticOutcome(BaseModel):
    column_index: int
    column: str
    levels: list[str]
    reference_level: str
    event_level: str


class LogisticPredictor(BaseModel):
    column_index: int
    column: str
    coding: Literal["numeric", "categorical"]
    levels: list[str] = Field(default_factory=list)
    reference_level: str | None = None


class LogisticCoefficient(BaseModel):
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
    odds_ratio: float
    or_ci_lower: float
    or_ci_upper: float


class LogisticOverall(BaseModel):
    statistic: float | None = None
    df: int | None = None
    p_value: float | None = None


class LogisticRegressionResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: LogisticRegressionParams
    outcome: LogisticOutcome | None = None
    predictors: list[LogisticPredictor] = Field(default_factory=list)
    available: bool
    note: str | None = None
    n_rows_used: int = 0
    n_rows_excluded: int = 0
    n_events: int = 0
    n_non_events: int = 0
    residual_degrees_of_freedom: int | None = None
    coefficients: list[LogisticCoefficient] = Field(default_factory=list)
    log_likelihood: float | None = None
    null_log_likelihood: float | None = None
    null_deviance: float | None = None
    residual_deviance: float | None = None
    aic: float | None = None
    mcfadden_r2: float | None = None
    overall: LogisticOverall = Field(default_factory=LogisticOverall)
    checks: list[AssumptionCheck] = Field(default_factory=list)
    summary: str = ""


__all__ = [
    "LogisticCoefficient",
    "LogisticOutcome",
    "LogisticOverall",
    "LogisticPredictor",
    "LogisticRegressionReferenceLevel",
    "LogisticRegressionColumn",
    "LogisticRegressionInput",
    "LogisticRegressionInputError",
    "LogisticRegressionParams",
    "LogisticRegressionResult",
]
