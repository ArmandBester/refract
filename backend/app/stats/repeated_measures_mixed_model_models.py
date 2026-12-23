"""Pydantic models for the random-intercept mixed model for repeated measures."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from app.stats.common import AssumptionCheck, BartlettResult, NormalityTest


class RepeatedMeasuresMixedModelInputError(ValueError):
    """Raised when a table cannot be used for the mixed model."""


class RepeatedMeasuresMixedModelColumn(BaseModel):
    title: str
    role: str = "value"
    group: str | None = None


class RepeatedMeasuresMixedModelParams(BaseModel):
    alpha: float = Field(default=0.05, gt=0.0, lt=1.0)
    adjustment: Literal["holm", "bonferroni"] = Field(default="holm")


class RepeatedMeasuresMixedModelInput(BaseModel):
    table_id: int
    table_name: str
    kind: str
    columns: list[RepeatedMeasuresMixedModelColumn]
    rows: list[list[str | None]]


class RepeatedMeasuresMixedModelGroupOption(BaseModel):
    group_index: int
    title: str
    column_index: int


class RepeatedMeasuresMixedModelRows(BaseModel):
    total_rows: int
    subjects: int
    conditions: int
    observations: int
    missing_cells: int
    non_numeric_cells: int


class RepeatedMeasuresMixedModelGroupSummary(BaseModel):
    group_index: int
    title: str
    column_index: int
    n: int
    missing: int
    non_numeric: int
    mean: float | None = None
    sd: float | None = None
    median: float | None = None
    normality: NormalityTest
    notes: list[str] = Field(default_factory=list)


class RepeatedMeasuresMixedModelVarianceComponent(BaseModel):
    source: str
    variance: float | None = None
    sd: float | None = None


class RepeatedMeasuresMixedModelResidual(BaseModel):
    subject: int
    condition: str
    fitted: float | None = None
    residual: float | None = None
    standardized_residual: float | None = None
    conditional_residual: float | None = None


class RepeatedMeasuresMixedModelSubjectEffect(BaseModel):
    subject: int
    random_effect: float | None = None


class RepeatedMeasuresMixedModelMissingnessPattern(BaseModel):
    missing_conditions: list[str] = Field(default_factory=list)
    subjects: int


class RepeatedMeasuresMixedModelMissingnessRateTest(BaseModel):
    available: bool
    statistic: float | None = None
    df: int | None = None
    p_value: float | None = None
    note: str | None = None


class RepeatedMeasuresMixedModelInfluence(BaseModel):
    subject: int
    cook_distance: float | None = None
    max_abs_residual: float | None = None
    flagged: bool = False


class RepeatedMeasuresMixedModelContrast(BaseModel):
    group_a: str
    group_b: str
    estimate: float | None = None
    standard_error: float | None = None
    df: float | None = None
    statistic: float | None = None
    p_value: float | None = None
    p_adjusted: float | None = None
    ci_lower: float | None = None
    ci_upper: float | None = None
    rejected: bool | None = None


class RepeatedMeasuresMixedModelFixedEffect(BaseModel):
    term: str
    estimate: float | None = None
    standard_error: float | None = None
    df: float | None = None
    statistic: float | None = None
    p_value: float | None = None


class RepeatedMeasuresMixedModelOmnibus(BaseModel):
    available: bool
    statistic: float | None = None
    df: int | None = None
    p_value: float | None = None
    subjects: int
    num_groups: int
    observations: int
    note: str | None = None


class RepeatedMeasuresMixedModelLikelihoodRatio(BaseModel):
    available: bool
    statistic: float | None = None
    df: int | None = None
    p_value: float | None = None
    log_likelihood_null: float | None = None
    log_likelihood_full: float | None = None
    note: str | None = None


class RepeatedMeasuresMixedModelResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: RepeatedMeasuresMixedModelParams
    groups: list[RepeatedMeasuresMixedModelGroupOption]
    rows: RepeatedMeasuresMixedModelRows
    group_summaries: list[RepeatedMeasuresMixedModelGroupSummary]
    fixed_effects: list[RepeatedMeasuresMixedModelFixedEffect]
    variance_components: list[RepeatedMeasuresMixedModelVarianceComponent]
    residual_variance: float | None = None
    residual_sd: float | None = None
    subject_variance: float | None = None
    subject_sd: float | None = None
    random_effects: list[RepeatedMeasuresMixedModelVarianceComponent]
    omnibus: RepeatedMeasuresMixedModelOmnibus
    likelihood_ratio: RepeatedMeasuresMixedModelLikelihoodRatio
    log_likelihood_null: float | None = None
    log_likelihood_full: float | None = None
    aic: float | None = None
    bic: float | None = None
    contrasts: list[RepeatedMeasuresMixedModelContrast] = Field(default_factory=list)
    residuals: list[RepeatedMeasuresMixedModelResidual] = Field(default_factory=list)
    influence: list[RepeatedMeasuresMixedModelInfluence] = Field(default_factory=list)
    subject_random_effects: list[RepeatedMeasuresMixedModelSubjectEffect] = Field(
        default_factory=list
    )
    residual_normality: NormalityTest
    residual_homogeneity: BartlettResult
    missingness_by_subject: list[int] = Field(default_factory=list)
    missingness_by_condition: list[int] = Field(default_factory=list)
    missingness_patterns: list[RepeatedMeasuresMixedModelMissingnessPattern] = Field(
        default_factory=list
    )
    missingness_rate_test: RepeatedMeasuresMixedModelMissingnessRateTest
    residual_plot: dict[str, Any] | None = None
    checks: list[AssumptionCheck]
    summary: str


__all__ = [
    "RepeatedMeasuresMixedModelColumn",
    "RepeatedMeasuresMixedModelContrast",
    "RepeatedMeasuresMixedModelInfluence",
    "RepeatedMeasuresMixedModelResidual",
    "RepeatedMeasuresMixedModelSubjectEffect",
    "RepeatedMeasuresMixedModelFixedEffect",
    "RepeatedMeasuresMixedModelGroupOption",
    "RepeatedMeasuresMixedModelGroupSummary",
    "RepeatedMeasuresMixedModelInput",
    "RepeatedMeasuresMixedModelInputError",
    "RepeatedMeasuresMixedModelLikelihoodRatio",
    "RepeatedMeasuresMixedModelMissingnessPattern",
    "RepeatedMeasuresMixedModelMissingnessRateTest",
    "RepeatedMeasuresMixedModelOmnibus",
    "RepeatedMeasuresMixedModelParams",
    "RepeatedMeasuresMixedModelResult",
    "RepeatedMeasuresMixedModelRows",
    "RepeatedMeasuresMixedModelVarianceComponent",
]
