"""Pydantic models for Nemenyi all-pairs post-hoc comparisons."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.stats.common import AssumptionCheck, RankDifferenceCI


class NemenyiInputError(ValueError):
    """Raised when a table cannot be used for Nemenyi comparisons."""


class NemenyiColumn(BaseModel):
    title: str
    role: str = "value"
    group: str | None = None


class NemenyiParams(BaseModel):
    alpha: float = Field(default=0.05, gt=0.0, lt=1.0)
    confidence_level: float = Field(default=0.95, gt=0.0, lt=1.0)


class NemenyiInput(BaseModel):
    table_id: int
    table_name: str
    kind: str
    columns: list[NemenyiColumn]
    rows: list[list[str | None]]


class NemenyiGroupOption(BaseModel):
    group_index: int
    title: str
    column_index: int


class NemenyiBlocks(BaseModel):
    total_rows: int
    blocks_used: int
    excluded_rows: int
    excluded_missing_cells: int
    excluded_non_numeric_cells: int


class NemenyiGroupSummary(BaseModel):
    group_index: int
    title: str
    column_index: int
    n: int
    missing: int
    non_numeric: int
    mean: float | None = None
    sd: float | None = None
    median: float | None = None
    rank_sum: float | None = None
    mean_rank: float | None = None
    notes: list[str] = Field(default_factory=list)


class NemenyiComparison(RankDifferenceCI):
    comparison_index: int
    group_a_index: int
    group_b_index: int
    group_a_title: str
    group_b_title: str
    available: bool
    q_statistic: float | None = None
    p_value: float | None = None
    mean_rank_difference: float | None = None
    rejected: bool | None = None
    note: str | None = None


class NemenyiResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: NemenyiParams
    groups: list[NemenyiGroupOption]
    blocks: NemenyiBlocks
    group_summaries: list[NemenyiGroupSummary]
    comparisons: list[NemenyiComparison]
    num_groups: int
    total_n: int
    ties_present: bool
    checks: list[AssumptionCheck]
    summary: str


__all__ = [
    "NemenyiBlocks",
    "NemenyiColumn",
    "NemenyiComparison",
    "NemenyiGroupOption",
    "NemenyiGroupSummary",
    "NemenyiInput",
    "NemenyiInputError",
    "NemenyiParams",
    "NemenyiResult",
]
