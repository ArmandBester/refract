"""Pydantic models for Friedman's repeated-measures test."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.stats.common import AssumptionCheck, NormalityTest


class FriedmanInputError(ValueError):
    """Raised when a table cannot be used for Friedman's test."""


class FriedmanColumn(BaseModel):
    title: str
    role: str = "value"
    group: str | None = None


class FriedmanParams(BaseModel):
    alpha: float = Field(default=0.05, gt=0.0, lt=1.0)


class FriedmanInput(BaseModel):
    table_id: int
    table_name: str
    kind: str
    columns: list[FriedmanColumn]
    rows: list[list[str | None]]


class FriedmanGroupOption(BaseModel):
    group_index: int
    title: str
    column_index: int


class FriedmanBlocks(BaseModel):
    total_rows: int
    blocks_used: int
    excluded_rows: int
    excluded_missing_cells: int
    excluded_non_numeric_cells: int


class FriedmanBlockSummary(BaseModel):
    row_index: int
    ranks: list[float]
    tied: bool


class FriedmanGroupSummary(BaseModel):
    group_index: int
    title: str
    column_index: int
    n: int
    missing: int
    non_numeric: int
    mean: float | None = None
    sd: float | None = None
    median: float | None = None
    q1: float | None = None
    q3: float | None = None
    iqr: float | None = None
    rank_sum: float | None = None
    mean_rank: float | None = None
    normality: NormalityTest
    notes: list[str] = Field(default_factory=list)


class FriedmanOmnibus(BaseModel):
    available: bool
    statistic: float | None = None
    df: int | None = None
    p_value: float | None = None
    total_blocks: int
    num_groups: int
    ties_present: bool
    tie_correction: float | None = None
    kendall_w: float | None = None
    note: str | None = None


class FriedmanResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: FriedmanParams
    groups: list[FriedmanGroupOption]
    blocks: FriedmanBlocks
    block_summaries: list[FriedmanBlockSummary]
    group_summaries: list[FriedmanGroupSummary]
    omnibus: FriedmanOmnibus
    checks: list[AssumptionCheck]
    summary: str


__all__ = [
    "FriedmanBlockSummary",
    "FriedmanBlocks",
    "FriedmanColumn",
    "FriedmanGroupOption",
    "FriedmanGroupSummary",
    "FriedmanInput",
    "FriedmanInputError",
    "FriedmanOmnibus",
    "FriedmanParams",
    "FriedmanResult",
]
