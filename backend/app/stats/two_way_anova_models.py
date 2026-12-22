"""Pydantic models for two-way ANOVA."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.stats.common import AssumptionCheck, BartlettResult, NormalityTest


class TwoWayAnovaInputError(ValueError):
    """Raised when a table cannot be used for two-way ANOVA."""


class TwoWayAnovaColumn(BaseModel):
    title: str
    role: str = "value"
    group: str | None = None


class TwoWayAnovaParams(BaseModel):
    alpha: float = Field(default=0.05, gt=0.0, lt=1.0)


class TwoWayAnovaInput(BaseModel):
    table_id: int
    table_name: str
    kind: str
    columns: list[TwoWayAnovaColumn]
    rows: list[list[str | None]]


class TwoWayAnovaEffect(BaseModel):
    source: str
    ss: float | None = None
    df: float | None = None
    ms: float | None = None
    statistic: float | None = None
    p_value: float | None = None
    partial_eta_squared: float | None = None


class TwoWayAnovaCellSummary(BaseModel):
    factor_a_index: int
    factor_a_level: str
    factor_b_index: int
    factor_b_level: str
    n: int
    missing: int = 0
    non_numeric: int = 0
    mean: float | None = None
    sd: float | None = None
    notes: list[str] = Field(default_factory=list)


class TwoWayAnovaResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: TwoWayAnovaParams
    factor_a_levels: list[str]
    factor_b_levels: list[str]
    cell_summaries: list[TwoWayAnovaCellSummary]
    factor_a_means: list[float | None] = Field(default_factory=list)
    factor_b_means: list[float | None] = Field(default_factory=list)
    effects: list[TwoWayAnovaEffect]
    residual_normality: NormalityTest
    homogeneity: BartlettResult
    checks: list[AssumptionCheck]
    summary: str


__all__ = [
    "TwoWayAnovaCellSummary",
    "TwoWayAnovaColumn",
    "TwoWayAnovaEffect",
    "TwoWayAnovaInput",
    "TwoWayAnovaInputError",
    "TwoWayAnovaParams",
    "TwoWayAnovaResult",
]
