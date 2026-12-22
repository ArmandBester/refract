"""Pydantic models for the post-test for trend after one-way ANOVA."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.stats.common import AssumptionCheck, BartlettResult, NormalityTest


class TrendTestInputError(ValueError):
    """Raised when a table cannot be used for the trend test."""


class TrendTestColumn(BaseModel):
    title: str
    role: str = "value"
    group: str | None = None


class TrendTestParams(BaseModel):
    alpha: float = Field(default=0.05, gt=0.0, lt=1.0)
    confidence_level: float = Field(default=0.95, gt=0.0, lt=1.0)


class TrendTestInput(BaseModel):
    table_id: int
    table_name: str
    kind: str
    columns: list[TrendTestColumn]
    rows: list[list[str | None]]


class TrendTestGroupOption(BaseModel):
    group_index: int
    title: str
    column_indices: list[int]


class TrendTestGroupSummary(BaseModel):
    group_index: int
    title: str
    column_indices: list[int]
    n: int
    missing: int
    non_numeric: int
    mean: float | None = None
    sd: float | None = None
    median: float | None = None
    normality: NormalityTest
    notes: list[str] = Field(default_factory=list)


class TrendTestAnova(BaseModel):
    available: bool
    mse: float | None = None
    df: int | None = None
    total_n: int
    num_groups: int
    note: str | None = None


class TrendTestTrend(BaseModel):
    available: bool
    slope: float | None = None
    standard_error: float | None = None
    t_statistic: float | None = None
    df: int | None = None
    p_value: float | None = None
    rejected: bool | None = None
    ci_lower: float | None = None
    ci_upper: float | None = None
    r_squared: float | None = None
    ss_linear: float | None = None
    note: str | None = None


class TrendTestLinearity(BaseModel):
    available: bool
    ss: float | None = None
    df: int | None = None
    f_statistic: float | None = None
    p_value: float | None = None
    rejected: bool | None = None
    note: str | None = None


class TrendTestResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: TrendTestParams
    groups: list[TrendTestGroupOption]
    group_summaries: list[TrendTestGroupSummary]
    anova: TrendTestAnova
    homogeneity: BartlettResult
    trend: TrendTestTrend
    linearity: TrendTestLinearity
    checks: list[AssumptionCheck]
    summary: str


__all__ = [
    "TrendTestAnova",
    "TrendTestColumn",
    "TrendTestGroupOption",
    "TrendTestGroupSummary",
    "TrendTestInput",
    "TrendTestInputError",
    "TrendTestLinearity",
    "TrendTestParams",
    "TrendTestResult",
    "TrendTestTrend",
]
