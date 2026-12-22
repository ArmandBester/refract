"""Pydantic models for Tamhane T2 post-hoc comparisons with unequal variances."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.stats.common import AssumptionCheck, BartlettResult, NormalityTest


class TamhaneT2InputError(ValueError):
    """Raised when a table cannot be used for Tamhane T2 comparisons."""


class TamhaneT2Column(BaseModel):
    title: str
    role: str = "value"
    group: str | None = None


class TamhaneT2Params(BaseModel):
    alpha: float = Field(default=0.05, gt=0.0, lt=1.0)
    confidence_level: float = Field(default=0.95, gt=0.0, lt=1.0)


class TamhaneT2Input(BaseModel):
    table_id: int
    table_name: str
    kind: str
    columns: list[TamhaneT2Column]
    rows: list[list[str | None]]


class TamhaneT2GroupOption(BaseModel):
    group_index: int
    title: str
    column_indices: list[int]


class TamhaneT2GroupSummary(BaseModel):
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


class TamhaneT2Comparison(BaseModel):
    comparison_index: int
    group_a_index: int
    group_b_index: int
    group_a_title: str
    group_b_title: str
    available: bool
    mean_difference: float | None = None
    standard_error: float | None = None
    df: float | None = None
    t_statistic: float | None = None
    t_critical: float | None = None
    p_value: float | None = None
    rejected: bool | None = None
    ci_lower: float | None = None
    ci_upper: float | None = None
    effect_size: float | None = None
    effect_size_ci_lower: float | None = None
    effect_size_ci_upper: float | None = None
    note: str | None = None


class TamhaneT2Result(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: TamhaneT2Params
    groups: list[TamhaneT2GroupOption]
    group_summaries: list[TamhaneT2GroupSummary]
    homogeneity: BartlettResult
    comparisons: list[TamhaneT2Comparison]
    checks: list[AssumptionCheck]
    summary: str


__all__ = [
    "TamhaneT2Column",
    "TamhaneT2Comparison",
    "TamhaneT2GroupOption",
    "TamhaneT2GroupSummary",
    "TamhaneT2Input",
    "TamhaneT2InputError",
    "TamhaneT2Params",
    "TamhaneT2Result",
]
