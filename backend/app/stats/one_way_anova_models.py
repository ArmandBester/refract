"""Pydantic models for one-way ANOVA."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.stats.common import AssumptionCheck, NormalityTest

OneWayAnovaTest = Literal["ordinary", "welch"]


class OneWayAnovaInputError(ValueError):
    """Raised when a table cannot be used for one-way ANOVA."""


class OneWayAnovaColumn(BaseModel):
    title: str
    role: str = "value"
    group: str | None = None


class OneWayAnovaParams(BaseModel):
    test: OneWayAnovaTest = "ordinary"
    alpha: float = Field(default=0.05, gt=0.0, lt=1.0)


class OneWayAnovaInput(BaseModel):
    table_id: int
    table_name: str
    kind: str
    columns: list[OneWayAnovaColumn]
    rows: list[list[str | None]]


class OneWayAnovaGroupOption(BaseModel):
    group_index: int
    title: str
    column_indices: list[int]


class OneWayAnovaGroupSummary(BaseModel):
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


class OneWayAnovaOmnibus(BaseModel):
    available: bool
    method: OneWayAnovaTest
    statistic: float | None = None
    df1: float | None = None
    df2: float | None = None
    p_value: float | None = None
    ss_between: float | None = None
    ss_within: float | None = None
    ss_total: float | None = None
    ms_between: float | None = None
    ms_within: float | None = None
    eta_squared: float | None = None
    omega_squared: float | None = None
    note: str | None = None


class OneWayAnovaHomogeneity(BaseModel):
    available: bool
    statistic: float | None = None
    df: int | None = None
    p_value: float | None = None
    note: str | None = None


class OneWayAnovaResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: OneWayAnovaParams
    groups: list[OneWayAnovaGroupOption]
    group_summaries: list[OneWayAnovaGroupSummary]
    omnibus: OneWayAnovaOmnibus
    homogeneity: OneWayAnovaHomogeneity
    checks: list[AssumptionCheck]
    summary: str


__all__ = [
    "OneWayAnovaColumn",
    "OneWayAnovaGroupOption",
    "OneWayAnovaGroupSummary",
    "OneWayAnovaHomogeneity",
    "OneWayAnovaInput",
    "OneWayAnovaInputError",
    "OneWayAnovaOmnibus",
    "OneWayAnovaParams",
    "OneWayAnovaResult",
    "OneWayAnovaTest",
]
