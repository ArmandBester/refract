"""Pydantic models for Tukey HSD post-hoc comparisons after one-way ANOVA."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.stats.common import AssumptionCheck, BartlettResult, NormalityTest


class TukeyHsdInputError(ValueError):
    """Raised when a table cannot be used for Tukey HSD comparisons."""


class TukeyHsdColumn(BaseModel):
    title: str
    role: str = "value"
    group: str | None = None


class TukeyHsdParams(BaseModel):
    alpha: float = Field(default=0.05, gt=0.0, lt=1.0)
    confidence_level: float = Field(default=0.95, gt=0.0, lt=1.0)


class TukeyHsdInput(BaseModel):
    table_id: int
    table_name: str
    kind: str
    columns: list[TukeyHsdColumn]
    rows: list[list[str | None]]


class TukeyHsdGroupOption(BaseModel):
    group_index: int
    title: str
    column_indices: list[int]


class TukeyHsdGroupSummary(BaseModel):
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


class TukeyHsdAnova(BaseModel):
    available: bool
    mse: float | None = None
    df: int | None = None
    q_critical: float | None = None
    total_n: int
    num_groups: int
    note: str | None = None


class TukeyHsdComparison(BaseModel):
    comparison_index: int
    group_a_index: int
    group_b_index: int
    group_a_title: str
    group_b_title: str
    available: bool
    mean_difference: float | None = None
    standard_error: float | None = None
    q_statistic: float | None = None
    p_value: float | None = None
    rejected: bool | None = None
    ci_lower: float | None = None
    ci_upper: float | None = None
    effect_size: float | None = None
    effect_size_ci_lower: float | None = None
    effect_size_ci_upper: float | None = None
    note: str | None = None


class TukeyHsdResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: TukeyHsdParams
    groups: list[TukeyHsdGroupOption]
    group_summaries: list[TukeyHsdGroupSummary]
    anova: TukeyHsdAnova
    homogeneity: BartlettResult
    comparisons: list[TukeyHsdComparison]
    checks: list[AssumptionCheck]
    summary: str


__all__ = [
    "TukeyHsdAnova",
    "TukeyHsdColumn",
    "TukeyHsdComparison",
    "TukeyHsdGroupOption",
    "TukeyHsdGroupSummary",
    "TukeyHsdInput",
    "TukeyHsdInputError",
    "TukeyHsdParams",
    "TukeyHsdResult",
]
