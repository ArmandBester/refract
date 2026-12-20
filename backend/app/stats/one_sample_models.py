"""Pydantic models for the one-sample t and Wilcoxon analyses."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.stats.common import AssumptionCheck, NormalityTest

Alternative = Literal["two-sided", "less", "greater"]
OneSampleTest = Literal["t", "wilcoxon"]
CiMethod = Literal["exact", "normal_approximation"]


class OneSampleInputError(ValueError):
    """Raised when a table cannot be used for a one-sample test."""


class OneSampleParams(BaseModel):
    test: OneSampleTest = "t"
    null_value: float = 0.0
    alternative: Alternative = "two-sided"
    confidence_level: float = Field(default=0.95, gt=0.0, lt=1.0)
    alpha: float = Field(default=0.05, gt=0.0, lt=1.0)
    continuity_correction: bool = True


class OneSampleInput(BaseModel):
    table_id: int
    table_name: str
    kind: str
    column_titles: list[str]
    rows: list[list[str | None]]


class TTestResult(BaseModel):
    available: bool
    statistic: float | None = None
    df: int | None = None
    p_value: float | None = None
    mean_difference: float | None = None
    ci_lower: float | None = None
    ci_upper: float | None = None
    effect_size: float | None = None
    note: str | None = None


class WilcoxonResult(BaseModel):
    available: bool
    statistic: float | None = None
    p_value: float | None = None
    method: Literal["exact", "normal_approximation"] | None = None
    z: float | None = None
    effect_size: float | None = None
    pseudo_median: float | None = None
    ci_lower: float | None = None
    ci_upper: float | None = None
    ci_method: CiMethod | None = None
    achieved_confidence_level: float | None = None
    zeros: int = 0
    ties: bool = False
    n_used: int = 0
    note: str | None = None


class OneSampleColumnResult(BaseModel):
    column_index: int
    title: str
    n: int
    missing: int
    non_numeric: int
    mean: float | None = None
    sd: float | None = None
    median: float | None = None
    normality: NormalityTest
    t_test: TTestResult | None = None
    wilcoxon: WilcoxonResult | None = None
    notes: list[str] = Field(default_factory=list)


class OneSampleResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: OneSampleParams
    columns: list[OneSampleColumnResult]
    checks: list[AssumptionCheck]
    summary: str


__all__ = [
    "Alternative",
    "CiMethod",
    "OneSampleColumnResult",
    "OneSampleInput",
    "OneSampleInputError",
    "OneSampleParams",
    "OneSampleResult",
    "OneSampleTest",
    "TTestResult",
    "WilcoxonResult",
]
