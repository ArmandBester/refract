"""Pydantic models for the nested mixed model (nested t test / nested one-way ANOVA)."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from app.stats.common import AssumptionCheck, BartlettResult, NormalityTest


class NestedInputError(ValueError):
    """Raised when a table cannot be used for the nested analysis."""


class NestedColumn(BaseModel):
    title: str
    role: str = "value"
    group: str | None = None


class NestedParams(BaseModel):
    alpha: float = Field(default=0.05, gt=0.0, lt=1.0)
    confidence_level: float = Field(default=0.95, gt=0.0, lt=1.0)
    adjustment: str = Field(default="holm")
    reml: bool = Field(default=False)


class NestedInput(BaseModel):
    table_id: int
    table_name: str
    kind: str
    columns: list[NestedColumn]
    rows: list[list[str | None]]


class NestedGroupOption(BaseModel):
    group_index: int
    title: str
    column_indices: list[int] = Field(default_factory=list)


class NestedGroupSummary(BaseModel):
    group_index: int
    title: str
    subcolumn_count: int
    n: int
    missing: int
    non_numeric: int
    mean: float | None = None
    sd: float | None = None
    median: float | None = None
    subcolumn_spread: float | None = None
    normality: NormalityTest
    notes: list[str] = Field(default_factory=list)


class NestedSubcolumnSummary(BaseModel):
    group_index: int
    group_title: str
    column_index: int
    title: str
    n: int
    mean: float | None = None
    sd: float | None = None


class NestedVarianceComponent(BaseModel):
    source: str
    variance: float | None = None
    sd: float | None = None


class NestedResidual(BaseModel):
    condition: str
    fitted: float | None = None
    residual: float | None = None
    standardized_residual: float | None = None



class NestedRows(BaseModel):
    total_rows: int
    groups: int
    subcolumns: int
    observations: int
    missing_cells: int
    non_numeric_cells: int


class NestedOmnibus(BaseModel):
    available: bool
    statistic: float | None = None
    df: int | None = None
    p_value: float | None = None
    groups: int
    subcolumns: int
    observations: int
    note: str | None = None


class NestedLikelihoodRatio(BaseModel):
    available: bool
    statistic: float | None = None
    df: int | None = None
    p_value: float | None = None
    log_likelihood_null: float | None = None
    log_likelihood_full: float | None = None
    note: str | None = None


class NestedFixedEffect(BaseModel):
    group_index: int
    title: str
    estimate: float | None = None
    standard_error: float | None = None
    df: float | None = None
    statistic: float | None = None
    p_value: float | None = None


class NestedContrast(BaseModel):
    group_a_index: int
    group_b_index: int
    group_a_title: str
    group_b_title: str
    estimate: float | None = None
    standard_error: float | None = None
    df: float | None = None
    statistic: float | None = None
    p_value: float | None = None
    p_adjusted: float | None = None
    ci_lower: float | None = None
    ci_upper: float | None = None
    rejected: bool | None = None


class NestedResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: NestedParams
    groups: list[NestedGroupOption]
    group_summaries: list[NestedGroupSummary]
    subcolumns: list[NestedSubcolumnSummary]
    rows: NestedRows
    fixed_effects: list[NestedFixedEffect]
    variance_components: list[NestedVarianceComponent]
    subcolumn_variance: float | None = None
    subcolumn_sd: float | None = None
    residual_variance: float | None = None
    residual_sd: float | None = None
    residual_normality: NormalityTest
    residual_homogeneity: BartlettResult
    omnibus: NestedOmnibus
    likelihood_ratio: NestedLikelihoodRatio
    log_likelihood_null: float | None = None
    log_likelihood_full: float | None = None
    aic: float | None = None
    bic: float | None = None
    residuals: list[NestedResidual] = Field(default_factory=list)
    residual_plot: dict[str, Any] | None = None
    qq_plot: dict[str, Any] | None = None
    contrasts: list[NestedContrast] = Field(default_factory=list)
    checks: list[AssumptionCheck] = Field(default_factory=list)
    summary: str = ""


__all__ = [
    "NestedColumn",
    "NestedContrast",
    "NestedGroupOption",
    "NestedLikelihoodRatio",
    "NestedOmnibus",
    "NestedResidual",
    "NestedRows",
    "NestedFixedEffect",
    "NestedGroupSummary",
    "NestedInput",
    "NestedInputError",
    "NestedParams",
    "NestedResult",
    "NestedSubcolumnSummary",
    "NestedVarianceComponent",
]
