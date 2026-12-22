"""Pydantic models for the Kruskal-Wallis omnibus test."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.stats.common import AssumptionCheck, NormalityTest


class KruskalWallisInputError(ValueError):
    """Raised when a table cannot be used for the Kruskal-Wallis test."""


class KruskalWallisColumn(BaseModel):
    title: str
    role: str = "value"
    group: str | None = None


class KruskalWallisParams(BaseModel):
    alpha: float = Field(default=0.05, gt=0.0, lt=1.0)


class KruskalWallisInput(BaseModel):
    table_id: int
    table_name: str
    kind: str
    columns: list[KruskalWallisColumn]
    rows: list[list[str | None]]


class KruskalWallisGroupOption(BaseModel):
    group_index: int
    title: str
    column_indices: list[int]


class KruskalWallisGroupSummary(BaseModel):
    group_index: int
    title: str
    column_indices: list[int]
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


class KruskalWallisOmnibus(BaseModel):
    available: bool
    statistic: float | None = None
    df: int | None = None
    p_value: float | None = None
    total_n: int
    num_groups: int
    ties_present: bool
    tie_correction: float | None = None
    epsilon_squared: float | None = None
    note: str | None = None


class KruskalWallisResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: KruskalWallisParams
    groups: list[KruskalWallisGroupOption]
    group_summaries: list[KruskalWallisGroupSummary]
    omnibus: KruskalWallisOmnibus
    checks: list[AssumptionCheck]
    summary: str


__all__ = [
    "KruskalWallisColumn",
    "KruskalWallisGroupOption",
    "KruskalWallisGroupSummary",
    "KruskalWallisInput",
    "KruskalWallisInputError",
    "KruskalWallisOmnibus",
    "KruskalWallisParams",
    "KruskalWallisResult",
]
