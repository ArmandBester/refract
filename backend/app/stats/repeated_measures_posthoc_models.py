"""Pydantic models for repeated-measures pairwise post-hoc tests."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.stats.common import AssumptionCheck, NormalityTest
from app.stats.p_adjust import AdjustmentMethod
from app.stats.two_group_models import Alternative

RepeatedMeasuresPosthocAdjustment = AdjustmentMethod


class RepeatedMeasuresPosthocInputError(ValueError):
    """Raised when a table cannot be used for repeated-measures post-hoc tests."""


class RepeatedMeasuresPosthocColumn(BaseModel):
    title: str
    role: str = "value"
    group: str | None = None


class RepeatedMeasuresPosthocParams(BaseModel):
    alternative: Alternative = "two-sided"
    confidence_level: float = Field(default=0.95, gt=0.0, lt=1.0)
    alpha: float = Field(default=0.05, gt=0.0, lt=1.0)
    adjustment: RepeatedMeasuresPosthocAdjustment = "holm"


class RepeatedMeasuresPosthocInput(BaseModel):
    table_id: int
    table_name: str
    kind: str
    columns: list[RepeatedMeasuresPosthocColumn]
    rows: list[list[str | None]]


class RepeatedMeasuresPosthocGroupOption(BaseModel):
    group_index: int
    title: str
    column_index: int


class RepeatedMeasuresPosthocGroupSummary(BaseModel):
    group_index: int
    title: str
    column_index: int
    n: int
    missing: int
    non_numeric: int
    mean: float | None = None
    sd: float | None = None
    median: float | None = None
    normality: NormalityTest
    notes: list[str] = Field(default_factory=list)


class RepeatedMeasuresPosthocComparison(BaseModel):
    comparison_index: int
    group_a_index: int
    group_b_index: int
    group_a_title: str
    group_b_title: str
    available: bool
    n_pairs: int
    mean_difference: float | None = None
    ci_lower: float | None = None
    ci_upper: float | None = None
    statistic: float | None = None
    df: float | None = None
    p_value: float | None = None
    p_adjusted: float | None = None
    raw_rejected: bool | None = None
    rejected: bool | None = None
    effect_size: float | None = None
    note: str | None = None


class RepeatedMeasuresPosthocAdjustmentResult(BaseModel):
    method: RepeatedMeasuresPosthocAdjustment
    total_comparisons: int
    family_size: int
    raw_rejections: int
    adjusted_rejections: int


class RepeatedMeasuresPosthocResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: RepeatedMeasuresPosthocParams
    groups: list[RepeatedMeasuresPosthocGroupOption]
    group_summaries: list[RepeatedMeasuresPosthocGroupSummary]
    comparisons: list[RepeatedMeasuresPosthocComparison]
    adjustment: RepeatedMeasuresPosthocAdjustmentResult
    checks: list[AssumptionCheck]
    summary: str


__all__ = [
    "RepeatedMeasuresPosthocAdjustment",
    "RepeatedMeasuresPosthocAdjustmentResult",
    "RepeatedMeasuresPosthocColumn",
    "RepeatedMeasuresPosthocComparison",
    "RepeatedMeasuresPosthocGroupOption",
    "RepeatedMeasuresPosthocGroupSummary",
    "RepeatedMeasuresPosthocInput",
    "RepeatedMeasuresPosthocInputError",
    "RepeatedMeasuresPosthocParams",
    "RepeatedMeasuresPosthocResult",
]
