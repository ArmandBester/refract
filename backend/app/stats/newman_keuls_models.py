"""Pydantic models for Newman-Keuls post-hoc comparisons after one-way ANOVA."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.stats.common import AssumptionCheck, BartlettResult, NormalityTest


class NewmanKeulsInputError(ValueError):
    """Raised when a table cannot be used for Newman-Keuls comparisons."""


class NewmanKeulsColumn(BaseModel):
    title: str
    role: str = "value"
    group: str | None = None


class NewmanKeulsParams(BaseModel):
    alpha: float = Field(default=0.05, gt=0.0, lt=1.0)
    confidence_level: float = Field(default=0.95, gt=0.0, lt=1.0)


class NewmanKeulsInput(BaseModel):
    table_id: int
    table_name: str
    kind: str
    columns: list[NewmanKeulsColumn]
    rows: list[list[str | None]]


class NewmanKeulsGroupOption(BaseModel):
    group_index: int
    title: str
    column_indices: list[int]


class NewmanKeulsGroupSummary(BaseModel):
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


class NewmanKeulsAnova(BaseModel):
    available: bool
    mse: float | None = None
    df: int | None = None
    q_critical: float | None = None
    total_n: int
    num_groups: int
    note: str | None = None


class NewmanKeulsComparison(BaseModel):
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


class NewmanKeulsResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: NewmanKeulsParams
    groups: list[NewmanKeulsGroupOption]
    group_summaries: list[NewmanKeulsGroupSummary]
    anova: NewmanKeulsAnova
    homogeneity: BartlettResult
    comparisons: list[NewmanKeulsComparison]
    checks: list[AssumptionCheck]
    summary: str


__all__ = [
    "NewmanKeulsAnova",
    "NewmanKeulsColumn",
    "NewmanKeulsComparison",
    "NewmanKeulsGroupOption",
    "NewmanKeulsGroupSummary",
    "NewmanKeulsInput",
    "NewmanKeulsInputError",
    "NewmanKeulsParams",
    "NewmanKeulsResult",
]
