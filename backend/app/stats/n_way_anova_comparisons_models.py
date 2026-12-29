"""Pydantic models for N-way ANOVA pairwise and simple-effect comparisons."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.stats.common import AssumptionCheck
from app.stats.n_way_anova_models import NWayAnovaInputError

NWayAnovaComparisonAdjustment = Literal["holm"]
NWayAnovaComparisonsWeight = Literal["proportional"]
NWayAnovaComparisonsInputError = NWayAnovaInputError


class NWayAnovaComparisonRequest(BaseModel):
    margin: list[int] = Field(min_length=1)
    by: list[int] = Field(default_factory=list)


class NWayAnovaComparisonsParams(BaseModel):
    response_column: int = Field(ge=0)
    factor_columns: list[int] = Field(min_length=2, max_length=5)
    requests: list[NWayAnovaComparisonRequest] = Field(min_length=1)
    confidence_level: float = Field(default=0.95, gt=0.0, lt=1.0)
    weights: NWayAnovaComparisonsWeight = "proportional"
    adjustment: NWayAnovaComparisonAdjustment = "holm"


class NWayAnovaComparisonsFactor(BaseModel):
    column_index: int
    column: str
    levels: list[str]


class NWayAnovaComparison(BaseModel):
    comparison_index: int
    request_index: int
    source: str
    by_source: str | None = None
    margin: list[int]
    by: list[int]
    margin_level_indices_a: list[int]
    margin_level_indices_b: list[int]
    margin_levels_a: list[str]
    margin_levels_b: list[str]
    by_level_indices: list[int]
    by_levels: list[str]
    available: bool
    estimate: float | None = None
    standard_error: float | None = None
    df: float | None = None
    t_statistic: float | None = None
    p_value: float | None = None
    p_value_adjusted: float | None = None
    ci_lower: float | None = None
    ci_upper: float | None = None
    note: str | None = None


class NWayAnovaAdjustmentSummary(BaseModel):
    method: NWayAnovaComparisonAdjustment
    total_comparisons: int
    available_comparisons: int
    unavailable_comparisons: int
    family_count: int
    max_family_size: int


class NWayAnovaComparisonsResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: NWayAnovaComparisonsParams
    response_column: int
    response_title: str
    factors: list[NWayAnovaComparisonsFactor]
    n_rows_used: int
    n_rows_excluded: int
    residual_df: float
    residual_ms: float | None = None
    comparisons: list[NWayAnovaComparison]
    adjustment: NWayAnovaAdjustmentSummary
    checks: list[AssumptionCheck]
    summary: str


__all__ = [
    "NWayAnovaAdjustmentSummary",
    "NWayAnovaComparison",
    "NWayAnovaComparisonAdjustment",
    "NWayAnovaComparisonRequest",
    "NWayAnovaComparisonsFactor",
    "NWayAnovaComparisonsInputError",
    "NWayAnovaComparisonsParams",
    "NWayAnovaComparisonsResult",
    "NWayAnovaComparisonsWeight",
]
