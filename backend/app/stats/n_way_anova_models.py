"""Pydantic models for N-way ANOVA on Multiple variables tables."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.stats.common import AssumptionCheck, BartlettResult, NormalityTest


class NWayAnovaInputError(ValueError):
    """Raised when a table or selection cannot be used for N-way ANOVA."""


class NWayAnovaParams(BaseModel):
    response_column: int = Field(ge=0)
    factor_columns: list[int] = Field(min_length=2, max_length=5)
    alpha: float = Field(default=0.05, gt=0.0, lt=1.0)


class NWayAnovaColumn(BaseModel):
    title: str
    role: str = "value"


class NWayAnovaInput(BaseModel):
    table_id: int
    table_name: str
    kind: str
    columns: list[NWayAnovaColumn]
    rows: list[list[str | None]]


class NWayAnovaFactor(BaseModel):
    column_index: int
    column: str
    levels: list[str]
    means: list[float | None] = Field(default_factory=list)


class NWayAnovaEffect(BaseModel):
    source: str
    factor_indices: list[int] = Field(default_factory=list)
    ss: float | None = None
    df: float | None = None
    ms: float | None = None
    statistic: float | None = None
    p_value: float | None = None
    partial_eta_squared: float | None = None


class NWayAnovaCellSummary(BaseModel):
    level_indices: list[int]
    levels: list[str]
    n: int
    mean: float | None = None
    sd: float | None = None


class NWayAnovaResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: NWayAnovaParams
    response_column: int
    response_title: str
    factors: list[NWayAnovaFactor]
    n_rows_used: int
    n_rows_excluded: int
    cell_summaries: list[NWayAnovaCellSummary]
    effects: list[NWayAnovaEffect]
    residual_normality: NormalityTest
    homogeneity: BartlettResult
    checks: list[AssumptionCheck]
    summary: str


__all__ = [
    "NWayAnovaCellSummary",
    "NWayAnovaColumn",
    "NWayAnovaEffect",
    "NWayAnovaFactor",
    "NWayAnovaInput",
    "NWayAnovaInputError",
    "NWayAnovaParams",
    "NWayAnovaResult",
]
