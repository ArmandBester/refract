"""Pydantic models for Dunnett post-hoc comparisons against a control group."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.stats.common import AssumptionCheck, BartlettResult, NormalityTest


class DunnettInputError(ValueError):
    """Raised when a table cannot be used for Dunnett comparisons."""


class DunnettColumn(BaseModel):
    title: str
    role: str = "value"
    group: str | None = None


class DunnettParams(BaseModel):
    alpha: float = Field(default=0.05, gt=0.0, lt=1.0)
    confidence_level: float = Field(default=0.95, gt=0.0, lt=1.0)
    control_group_index: int = Field(default=0, ge=0)


class DunnettInput(BaseModel):
    table_id: int
    table_name: str
    kind: str
    columns: list[DunnettColumn]
    rows: list[list[str | None]]


class DunnettGroupOption(BaseModel):
    group_index: int
    title: str
    column_indices: list[int]


class DunnettGroupSummary(BaseModel):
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


class DunnettAnova(BaseModel):
    available: bool
    mse: float | None = None
    df: int | None = None
    d_critical: float | None = None
    total_n: int
    num_groups: int
    note: str | None = None


class DunnettComparison(BaseModel):
    comparison_index: int
    group_index: int
    group_title: str
    control_group_index: int
    control_group_title: str
    available: bool
    mean_difference: float | None = None
    standard_error: float | None = None
    t_statistic: float | None = None
    p_value: float | None = None
    rejected: bool | None = None
    ci_lower: float | None = None
    ci_upper: float | None = None
    effect_size: float | None = None
    effect_size_ci_lower: float | None = None
    effect_size_ci_upper: float | None = None
    note: str | None = None


class DunnettResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: DunnettParams
    groups: list[DunnettGroupOption]
    group_summaries: list[DunnettGroupSummary]
    anova: DunnettAnova
    homogeneity: BartlettResult
    comparisons: list[DunnettComparison]
    checks: list[AssumptionCheck]
    summary: str


__all__ = [
    "DunnettAnova",
    "DunnettColumn",
    "DunnettComparison",
    "DunnettGroupOption",
    "DunnettGroupSummary",
    "DunnettInput",
    "DunnettInputError",
    "DunnettParams",
    "DunnettResult",
]
