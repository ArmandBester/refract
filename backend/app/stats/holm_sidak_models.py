"""Pydantic models for Holm-Sidak post-hoc comparisons with unequal variances."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.stats.common import AssumptionCheck, BartlettResult, NormalityTest


class HolmSidakInputError(ValueError):
    """Raised when a table cannot be used for Holm-Sidak comparisons."""


class HolmSidakColumn(BaseModel):
    title: str
    role: str = "value"
    group: str | None = None


class HolmSidakParams(BaseModel):
    alpha: float = Field(default=0.05, gt=0.0, lt=1.0)
    confidence_level: float = Field(default=0.95, gt=0.0, lt=1.0)


class HolmSidakInput(BaseModel):
    table_id: int
    table_name: str
    kind: str
    columns: list[HolmSidakColumn]
    rows: list[list[str | None]]


class HolmSidakGroupOption(BaseModel):
    group_index: int
    title: str
    column_indices: list[int]


class HolmSidakGroupSummary(BaseModel):
    group_index: int
    title: str
    column_indices: list[int]
    n: int
    missing: int
    non_numeric: int
    mean: float | None = None
    sd: float | None = None
    variance: float | None = None
    median: float | None = None
    normality: NormalityTest
    notes: list[str] = Field(default_factory=list)


class HolmSidakComparison(BaseModel):
    comparison_index: int
    group_a_index: int
    group_b_index: int
    group_a_title: str
    group_b_title: str
    available: bool
    mean_difference: float | None = None
    standard_error: float | None = None
    df: float | None = None
    t_statistic: float | None = None
    t_critical: float | None = None
    p_value: float | None = None
    rejected: bool | None = None
    ci_lower: float | None = None
    ci_upper: float | None = None
    effect_size: float | None = None
    effect_size_ci_lower: float | None = None
    effect_size_ci_upper: float | None = None
    note: str | None = None


class HolmSidakResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: HolmSidakParams
    groups: list[HolmSidakGroupOption]
    group_summaries: list[HolmSidakGroupSummary]
    homogeneity: BartlettResult
    comparisons: list[HolmSidakComparison]
    checks: list[AssumptionCheck]
    summary: str


__all__ = [
    "HolmSidakColumn",
    "HolmSidakComparison",
    "HolmSidakGroupOption",
    "HolmSidakGroupSummary",
    "HolmSidakInput",
    "HolmSidakInputError",
    "HolmSidakParams",
    "HolmSidakResult",
]
