"""Pydantic models for survival table analyses."""

from __future__ import annotations

import math

from pydantic import BaseModel, Field, model_validator

from app.stats.common import AssumptionCheck


class SurvivalInputError(ValueError):
    """Raised when a table cannot be used for a survival analysis."""


class SurvivalColumn(BaseModel):
    title: str
    role: str = "value"
    group: str | None = None


class SurvivalParams(BaseModel):
    alpha: float = Field(default=0.05, gt=0.0, lt=1.0)
    confidence_level: float = Field(default=0.95, gt=0.0, lt=1.0)
    trend_scores: dict[str, float] | None = None

    @model_validator(mode="after")
    def _validate_trend_scores(self) -> SurvivalParams:
        if self.trend_scores is not None and any(
            not math.isfinite(value) for value in self.trend_scores.values()
        ):
            raise ValueError("Trend scores must be finite numbers for every group.")
        return self


class SurvivalInput(BaseModel):
    table_id: int
    table_name: str
    kind: str
    columns: list[SurvivalColumn]
    rows: list[list[str | None]]


class SurvivalRows(BaseModel):
    total_rows: int
    subjects: int
    groups: int
    events: int
    censored: int
    missing_rows: int
    zero_time_rows: int


class KaplanMeierPoint(BaseModel):
    time: float
    n_at_risk: int
    events: int
    censored: int
    survival: float
    standard_error: float | None = None
    ci_lower: float | None = None
    ci_upper: float | None = None


class KaplanMeierCurve(BaseModel):
    group: str
    subjects: int
    events: int
    censored: int
    median_survival: float | None = None
    median_ci_lower: float | None = None
    median_ci_upper: float | None = None
    rmst: float
    points: list[KaplanMeierPoint] = Field(default_factory=list)


class LogRankGroup(BaseModel):
    group: str
    subjects: int
    events: int
    expected_events: float


class LogRankResult(BaseModel):
    available: bool
    statistic: float | None = None
    df: int | None = None
    p_value: float | None = None
    groups: list[LogRankGroup] = Field(default_factory=list)
    note: str | None = None


class LogRankTrendResult(BaseModel):
    available: bool
    statistic: float | None = None
    df: int | None = None
    p_value: float | None = None
    scores: dict[str, float] = Field(default_factory=dict)
    note: str | None = None


class SurvivalResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: SurvivalParams
    rows: SurvivalRows
    curves: list[KaplanMeierCurve]
    log_rank: LogRankResult
    log_rank_trend: LogRankTrendResult
    notes: list[str] = Field(default_factory=list)
    checks: list[AssumptionCheck]
    summary: str


__all__ = [
    "KaplanMeierCurve",
    "KaplanMeierPoint",
    "LogRankGroup",
    "LogRankResult",
    "LogRankTrendResult",
    "SurvivalColumn",
    "SurvivalInput",
    "SurvivalInputError",
    "SurvivalParams",
    "SurvivalResult",
    "SurvivalRows",
]
