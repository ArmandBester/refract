"""Pydantic models for two-group comparison analyses."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.stats.common import AssumptionCheck, NormalityTest

Alternative = Literal["two-sided", "less", "greater"]
TwoGroupTest = Literal[
    "student_t",
    "welch_t",
    "paired_t",
    "mann_whitney",
    "wilcoxon",
    "ks",
]
TwoGroupMethod = Literal["exact", "normal_approximation", "asymptotic"]


class TwoGroupInputError(ValueError):
    """Raised when a table cannot be used for the selected two-group comparison."""


class TwoGroupColumn(BaseModel):
    title: str
    role: str = "value"
    group: str | None = None


class TwoGroupParams(BaseModel):
    test: TwoGroupTest = "student_t"
    group_a: int = Field(default=0, ge=0)
    group_b: int = Field(default=1, ge=0)
    alternative: Alternative = "two-sided"
    confidence_level: float = Field(default=0.95, gt=0.0, lt=1.0)
    alpha: float = Field(default=0.05, gt=0.0, lt=1.0)
    continuity_correction: bool = True

    @model_validator(mode="after")
    def _validate_distinct_groups(self) -> TwoGroupParams:
        if self.group_a == self.group_b:
            raise ValueError("Choose two different groups for group_a and group_b.")
        return self


class TwoGroupInput(BaseModel):
    table_id: int
    table_name: str
    kind: str
    columns: list[TwoGroupColumn]
    rows: list[list[str | None]]


class GroupOption(BaseModel):
    group_index: int
    title: str
    column_indices: list[int]


class GroupSummaryResult(BaseModel):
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


class PairedResult(BaseModel):
    total_rows: int
    pairs_used: int
    excluded_rows: int
    excluded_missing_cells: int
    excluded_non_numeric_cells: int
    mean_difference: float | None = None
    sd_difference: float | None = None
    median_difference: float | None = None
    normality: NormalityTest


class TwoGroupTestResult(BaseModel):
    available: bool
    statistic: float | None = None
    df: float | None = None
    p_value: float | None = None
    estimate: float | None = None
    ci_lower: float | None = None
    ci_upper: float | None = None
    ci_method: TwoGroupMethod | None = None
    achieved_confidence_level: float | None = None
    effect_size: float | None = None
    method: TwoGroupMethod | None = None
    z: float | None = None
    zeros: int = 0
    ties: bool = False
    n_used: int | None = None
    note: str | None = None


class TwoGroupResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: TwoGroupParams
    groups: list[GroupOption]
    group_a: GroupSummaryResult
    group_b: GroupSummaryResult
    paired: PairedResult | None = None
    test: TwoGroupTestResult
    checks: list[AssumptionCheck]
    summary: str


__all__ = [
    "Alternative",
    "GroupOption",
    "GroupSummaryResult",
    "PairedResult",
    "TwoGroupColumn",
    "TwoGroupInput",
    "TwoGroupInputError",
    "TwoGroupMethod",
    "TwoGroupParams",
    "TwoGroupResult",
    "TwoGroupTest",
    "TwoGroupTestResult",
]
