"""Pydantic models for multiple t tests with multiple-comparison adjustment."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.stats.common import AssumptionCheck, NormalityTest
from app.stats.two_group_models import Alternative

MultipleTTest = Literal["student_t", "welch_t"]
ComparisonMode = Literal["all_pairs", "vs_control"]
MultipleTAdjustment = Literal[
    "benjamini_hochberg",
    "benjamini_krieger_yekutieli",
    "bonferroni",
]


class MultipleTInputError(ValueError):
    """Raised when a table cannot be used for multiple t tests."""


class MultipleTColumn(BaseModel):
    title: str
    role: str = "value"
    group: str | None = None


class MultipleTParams(BaseModel):
    test: MultipleTTest = "student_t"
    comparison_mode: ComparisonMode = "all_pairs"
    control_group: int = Field(default=0, ge=0)
    alternative: Alternative = "two-sided"
    confidence_level: float = Field(default=0.95, gt=0.0, lt=1.0)
    alpha: float = Field(default=0.05, gt=0.0, lt=1.0)
    adjustment: MultipleTAdjustment = "benjamini_hochberg"


class MultipleTInput(BaseModel):
    table_id: int
    table_name: str
    kind: str
    columns: list[MultipleTColumn]
    rows: list[list[str | None]]


class MultipleTGroupOption(BaseModel):
    group_index: int
    title: str
    column_indices: list[int]


class MultipleTGroupSummary(BaseModel):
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


class MultipleTComparison(BaseModel):
    comparison_index: int
    group_a_index: int
    group_b_index: int
    group_a_title: str
    group_b_title: str
    available: bool
    statistic: float | None = None
    df: float | None = None
    p_value: float | None = None
    adjusted_p_value: float | None = None
    estimate: float | None = None
    ci_lower: float | None = None
    ci_upper: float | None = None
    effect_size: float | None = None
    raw_rejected: bool | None = None
    rejected: bool | None = None
    note: str | None = None


class MultipleTAdjustmentResult(BaseModel):
    method: MultipleTAdjustment
    total_comparisons: int
    family_size: int
    raw_rejections: int
    adjusted_rejections: int


class MultipleTResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: MultipleTParams
    groups: list[MultipleTGroupOption]
    group_summaries: list[MultipleTGroupSummary]
    comparisons: list[MultipleTComparison]
    adjustment: MultipleTAdjustmentResult
    checks: list[AssumptionCheck]
    summary: str


__all__ = [
    "ComparisonMode",
    "MultipleTAdjustment",
    "MultipleTAdjustmentResult",
    "MultipleTColumn",
    "MultipleTComparison",
    "MultipleTGroupOption",
    "MultipleTGroupSummary",
    "MultipleTInput",
    "MultipleTInputError",
    "MultipleTParams",
    "MultipleTResult",
    "MultipleTTest",
]
