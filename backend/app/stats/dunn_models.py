"""Pydantic models for Dunn post-hoc pairwise comparisons."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.stats.common import AssumptionCheck, RankDifferenceCI
from app.stats.p_adjust import AdjustmentMethod

DunnPosthocAdjustment = AdjustmentMethod


class DunnPosthocInputError(ValueError):
    """Raised when a table cannot be used for Dunn post-hoc comparisons."""


class DunnPosthocColumn(BaseModel):
    title: str
    role: str = "value"
    group: str | None = None


class DunnPosthocParams(BaseModel):
    alpha: float = Field(default=0.05, gt=0.0, lt=1.0)
    confidence_level: float = Field(default=0.95, gt=0.0, lt=1.0)
    adjustment: DunnPosthocAdjustment = "holm"


class DunnPosthocInput(BaseModel):
    table_id: int
    table_name: str
    kind: str
    columns: list[DunnPosthocColumn]
    rows: list[list[str | None]]


class DunnPosthocGroupOption(BaseModel):
    group_index: int
    title: str
    column_indices: list[int]


class DunnPosthocGroupSummary(BaseModel):
    group_index: int
    title: str
    column_indices: list[int]
    n: int
    missing: int
    non_numeric: int
    mean: float | None = None
    sd: float | None = None
    median: float | None = None
    rank_sum: float | None = None
    mean_rank: float | None = None
    notes: list[str] = Field(default_factory=list)


class DunnPosthocComparison(RankDifferenceCI):
    comparison_index: int
    group_a_index: int
    group_b_index: int
    group_a_title: str
    group_b_title: str
    available: bool
    z_value: float | None = None
    p_value: float | None = None
    adjusted_p_value: float | None = None
    mean_rank_difference: float | None = None
    raw_rejected: bool | None = None
    rejected: bool | None = None
    note: str | None = None


class DunnPosthocAdjustmentResult(BaseModel):
    method: DunnPosthocAdjustment
    total_comparisons: int
    family_size: int
    raw_rejections: int
    adjusted_rejections: int


class DunnPosthocResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: DunnPosthocParams
    groups: list[DunnPosthocGroupOption]
    group_summaries: list[DunnPosthocGroupSummary]
    comparisons: list[DunnPosthocComparison]
    adjustment: DunnPosthocAdjustmentResult
    total_n: int
    num_groups: int
    ties_present: bool
    tie_correction: float | None = None
    checks: list[AssumptionCheck]
    summary: str


__all__ = [
    "DunnPosthocAdjustment",
    "DunnPosthocAdjustmentResult",
    "DunnPosthocColumn",
    "DunnPosthocComparison",
    "DunnPosthocGroupOption",
    "DunnPosthocGroupSummary",
    "DunnPosthocInput",
    "DunnPosthocInputError",
    "DunnPosthocParams",
    "DunnPosthocResult",
]
