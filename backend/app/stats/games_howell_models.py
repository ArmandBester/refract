"""Pydantic models for Games-Howell post-hoc comparisons with unequal variances."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.stats.common import AssumptionCheck, BartlettResult, NormalityTest


class GamesHowellInputError(ValueError):
    """Raised when a table cannot be used for Games-Howell comparisons."""


class GamesHowellColumn(BaseModel):
    title: str
    role: str = "value"
    group: str | None = None


class GamesHowellParams(BaseModel):
    alpha: float = Field(default=0.05, gt=0.0, lt=1.0)
    confidence_level: float = Field(default=0.95, gt=0.0, lt=1.0)


class GamesHowellInput(BaseModel):
    table_id: int
    table_name: str
    kind: str
    columns: list[GamesHowellColumn]
    rows: list[list[str | None]]


class GamesHowellGroupOption(BaseModel):
    group_index: int
    title: str
    column_indices: list[int]


class GamesHowellGroupSummary(BaseModel):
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


class GamesHowellComparison(BaseModel):
    comparison_index: int
    group_a_index: int
    group_b_index: int
    group_a_title: str
    group_b_title: str
    available: bool
    mean_difference: float | None = None
    standard_error: float | None = None
    df: float | None = None
    q_statistic: float | None = None
    q_critical: float | None = None
    p_value: float | None = None
    rejected: bool | None = None
    ci_lower: float | None = None
    ci_upper: float | None = None
    effect_size: float | None = None
    effect_size_ci_lower: float | None = None
    effect_size_ci_upper: float | None = None
    note: str | None = None


class GamesHowellResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: GamesHowellParams
    groups: list[GamesHowellGroupOption]
    group_summaries: list[GamesHowellGroupSummary]
    homogeneity: BartlettResult
    comparisons: list[GamesHowellComparison]
    checks: list[AssumptionCheck]
    summary: str


__all__ = [
    "GamesHowellColumn",
    "GamesHowellComparison",
    "GamesHowellGroupOption",
    "GamesHowellGroupSummary",
    "GamesHowellInput",
    "GamesHowellInputError",
    "GamesHowellParams",
    "GamesHowellResult",
]
