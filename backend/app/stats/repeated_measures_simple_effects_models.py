"""Pydantic models for repeated-measures simple-effects post-hoc tests."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.stats.common import AssumptionCheck

SimpleEffectAdjustment = Literal[
    "holm",
    "bonferroni",
    "benjamini_hochberg",
    "benjamini_krieger_yekutieli",
    "none",
]

SimpleEffectErrorTerm = Literal["separate", "pooled"]


class RepeatedMeasuresSimpleEffectsInputError(ValueError):
    """Raised when a table cannot be used for simple-effects post-hoc tests."""


class RepeatedMeasuresSimpleEffectsColumn(BaseModel):
    title: str
    role: str = "value"
    group: str | None = None


class RepeatedMeasuresSimpleEffectsParams(BaseModel):
    adjustment: SimpleEffectAdjustment = "holm"
    error_term: SimpleEffectErrorTerm = "separate"
    alpha: float = Field(default=0.05, gt=0.0, lt=1.0)
    confidence_level: float = Field(default=0.95, gt=0.0, lt=1.0)


class RepeatedMeasuresSimpleEffectsInput(BaseModel):
    table_id: int
    table_name: str
    kind: str
    columns: list[RepeatedMeasuresSimpleEffectsColumn]
    rows: list[list[str | None]]


class RepeatedMeasuresSimpleEffectsGroupOption(BaseModel):
    factor_a_index: int
    title: str
    column_indices: list[int]


class RepeatedMeasuresSimpleEffectsRowsGroup(BaseModel):
    factor_a_index: int
    title: str
    total_rows: int
    subjects_used: int
    excluded_rows: int
    excluded_missing_cells: int
    excluded_non_numeric_cells: int


class RepeatedMeasuresSimpleEffectsRows(BaseModel):
    total_rows: int
    subjects_used: int
    excluded_rows: int
    excluded_missing_cells: int
    excluded_non_numeric_cells: int
    groups: list[RepeatedMeasuresSimpleEffectsRowsGroup]


class SimpleEffectWithin(BaseModel):
    """Factor B simple main effect within one Factor A group."""

    factor_a_index: int
    factor_a_level: str
    available: bool
    n: int
    ss_between: float | None = None
    ss_error: float | None = None
    df1: int | None = None
    df2: int | None = None
    statistic: float | None = None
    p_value: float | None = None
    partial_eta_squared: float | None = None
    note: str | None = None


class SimpleEffectBetween(BaseModel):
    """Factor A simple main effect at one Factor B level."""

    factor_b_index: int
    factor_b_level: str
    available: bool
    n_total: int
    ss_between: float | None = None
    ss_error: float | None = None
    df1: int | None = None
    df2: int | None = None
    statistic: float | None = None
    p_value: float | None = None
    partial_eta_squared: float | None = None
    note: str | None = None


class WithinComparison(BaseModel):
    """Paired comparison of two Factor B levels within one Factor A group."""

    factor_a_index: int
    factor_a_level: str
    factor_b_a_index: int
    factor_b_b_index: int
    factor_b_a_level: str
    factor_b_b_level: str
    available: bool
    n_pairs: int
    mean_difference: float | None = None
    ci_lower: float | None = None
    ci_upper: float | None = None
    statistic: float | None = None
    df: float | None = None
    p_value: float | None = None
    p_adjusted: float | None = None
    rejected: bool | None = None
    effect_size: float | None = None
    effect_size_ci_lower: float | None = None
    effect_size_ci_upper: float | None = None
    note: str | None = None


class BetweenComparison(BaseModel):
    """Unpaired comparison of two Factor A groups at one Factor B level."""

    factor_b_index: int
    factor_b_level: str
    factor_a_a_index: int
    factor_a_b_index: int
    factor_a_a_level: str
    factor_a_b_level: str
    available: bool
    n_a: int
    n_b: int
    mean_difference: float | None = None
    ci_lower: float | None = None
    ci_upper: float | None = None
    statistic: float | None = None
    df: float | None = None
    p_value: float | None = None
    p_adjusted: float | None = None
    rejected: bool | None = None
    effect_size: float | None = None
    effect_size_ci_lower: float | None = None
    effect_size_ci_upper: float | None = None
    note: str | None = None


class RepeatedMeasuresSimpleEffectsResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: RepeatedMeasuresSimpleEffectsParams
    factor_a_levels: list[str]
    factor_b_levels: list[str]
    groups: list[RepeatedMeasuresSimpleEffectsGroupOption]
    rows: RepeatedMeasuresSimpleEffectsRows
    simple_effects_b: list[SimpleEffectWithin]
    simple_effects_a: list[SimpleEffectBetween]
    within_comparisons: list[WithinComparison]
    between_comparisons: list[BetweenComparison]
    checks: list[AssumptionCheck]
    summary: str


__all__ = [
    "BetweenComparison",
    "RepeatedMeasuresSimpleEffectsColumn",
    "RepeatedMeasuresSimpleEffectsGroupOption",
    "RepeatedMeasuresSimpleEffectsInput",
    "RepeatedMeasuresSimpleEffectsInputError",
    "RepeatedMeasuresSimpleEffectsParams",
    "RepeatedMeasuresSimpleEffectsResult",
    "RepeatedMeasuresSimpleEffectsRows",
    "RepeatedMeasuresSimpleEffectsRowsGroup",
    "SimpleEffectAdjustment",
    "SimpleEffectBetween",
    "SimpleEffectErrorTerm",
    "SimpleEffectWithin",
    "WithinComparison",
]
