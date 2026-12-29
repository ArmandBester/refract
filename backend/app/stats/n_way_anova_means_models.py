"""Pydantic models for N-way ANOVA model-adjusted means."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.stats.common import AssumptionCheck
from app.stats.n_way_anova_models import NWayAnovaInputError

NWayAnovaMeansWeight = Literal["proportional"]
NWayAnovaMeansInputError = NWayAnovaInputError


class NWayAnovaMeansParams(BaseModel):
    response_column: int = Field(ge=0)
    factor_columns: list[int] = Field(min_length=2, max_length=5)
    margins: list[list[int]] = Field(min_length=1)
    confidence_level: float = Field(default=0.95, gt=0.0, lt=1.0)
    weights: NWayAnovaMeansWeight = "proportional"


class NWayAnovaMeansFactor(BaseModel):
    column_index: int
    column: str
    levels: list[str]


class NWayAnovaAdjustedMean(BaseModel):
    margin_index: int
    source: str
    factor_indices: list[int]
    level_indices: list[int]
    levels: list[str]
    available: bool
    estimate: float | None = None
    standard_error: float | None = None
    df: float | None = None
    ci_lower: float | None = None
    ci_upper: float | None = None
    note: str | None = None


class NWayAnovaMeansResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: NWayAnovaMeansParams
    response_column: int
    response_title: str
    factors: list[NWayAnovaMeansFactor]
    n_rows_used: int
    n_rows_excluded: int
    residual_df: float
    residual_ms: float | None = None
    means: list[NWayAnovaAdjustedMean]
    checks: list[AssumptionCheck]
    summary: str


__all__ = [
    "NWayAnovaAdjustedMean",
    "NWayAnovaMeansFactor",
    "NWayAnovaMeansInputError",
    "NWayAnovaMeansParams",
    "NWayAnovaMeansResult",
    "NWayAnovaMeansWeight",
]
