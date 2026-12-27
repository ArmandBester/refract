"""Pydantic models for principal component analysis on Multiple variables tables."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from app.stats.common import AssumptionCheck


class PcaInputError(ValueError):
    """Raised when a table or selection cannot be used for PCA."""


class PcaParams(BaseModel):
    column_indices: list[int] = Field(min_length=2, max_length=500)
    components: int = Field(default=2, ge=1, le=500)
    parallel_analysis: bool = True
    parallel_replicates: int = Field(default=1000, ge=1, le=10_000)
    parallel_percentile: float = Field(default=95.0, gt=50.0, lt=100.0)
    seed: int = Field(default=0, ge=0, le=4_294_967_295)


class PcaColumn(BaseModel):
    title: str
    role: str = "value"


class PcaInput(BaseModel):
    table_id: int
    table_name: str
    kind: str
    columns: list[PcaColumn]
    rows: list[list[str | None]]


class PcaVariableSummary(BaseModel):
    column_index: int
    column: str
    mean: float
    standard_deviation: float


class PcaEigenvalue(BaseModel):
    component: int
    eigenvalue: float
    proportion_of_variance: float
    cumulative_proportion: float
    kaiser_retained: bool
    parallel_retained: bool | None = None


class PcaKaiser(BaseModel):
    threshold: float = 1.0
    retained_components: int = 0


class PcaParallelAnalysis(BaseModel):
    available: bool
    replicates: int
    percentile: float
    seed: int
    thresholds: list[float] = Field(default_factory=list)
    retained_components: int | None = None
    note: str | None = None


class PcaVariableLoading(BaseModel):
    column_index: int
    column: str
    loading: float


class PcaComponentLoadings(BaseModel):
    component: int
    loadings: list[PcaVariableLoading] = Field(default_factory=list)


class PcaScore(BaseModel):
    row_index: int
    scores: list[float] = Field(default_factory=list)


class PcaResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: PcaParams
    available: bool
    note: str | None = None
    n_rows_used: int = 0
    n_rows_excluded: int = 0
    column_indices: list[int] = Field(default_factory=list)
    column_titles: list[str] = Field(default_factory=list)
    available_components: int = 0
    reported_components: int = 0
    kaiser: PcaKaiser
    parallel_analysis: PcaParallelAnalysis
    variables: list[PcaVariableSummary] = Field(default_factory=list)
    eigenvalues: list[PcaEigenvalue] = Field(default_factory=list)
    loadings: list[PcaComponentLoadings] = Field(default_factory=list)
    scores: list[PcaScore] = Field(default_factory=list)
    checks: list[AssumptionCheck] = Field(default_factory=list)
    summary: str = ""
    scree_plot: dict[str, Any] | None = None
    loadings_plot: dict[str, Any] | None = None
    biplot: dict[str, Any] | None = None


__all__ = [
    "PcaColumn",
    "PcaComponentLoadings",
    "PcaEigenvalue",
    "PcaInput",
    "PcaInputError",
    "PcaKaiser",
    "PcaParallelAnalysis",
    "PcaParams",
    "PcaResult",
    "PcaScore",
    "PcaVariableLoading",
    "PcaVariableSummary",
]
