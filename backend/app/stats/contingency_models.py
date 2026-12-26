"""Pydantic models for contingency table analyses."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.stats.common import AssumptionCheck

EffectMethod = Literal["woolf_log"]


class ContingencyInputError(ValueError):
    """Raised when a table cannot be used for a contingency table analysis."""


class ContingencyColumn(BaseModel):
    title: str
    role: str = "value"
    group: str | None = None


class ContingencyParams(BaseModel):
    alpha: float = Field(default=0.05, gt=0.0, lt=1.0)
    yates_correction: bool = False
    confidence_level: float = Field(default=0.95, gt=0.0, lt=1.0)


class ContingencyInput(BaseModel):
    table_id: int
    table_name: str
    kind: str
    columns: list[ContingencyColumn]
    rows: list[list[str | None]]


class ChiSquareResult(BaseModel):
    available: bool
    statistic: float | None = None
    df: int | None = None
    p_value: float | None = None
    yates_correction: bool
    note: str | None = None


class FisherExactResult(BaseModel):
    available: bool
    p_value: float | None = None
    alternative: Literal["two-sided"] = "two-sided"
    note: str | None = None


class EffectEstimate(BaseModel):
    available: bool
    estimate: float | None = None
    ci_lower: float | None = None
    ci_upper: float | None = None
    method: EffectMethod = "woolf_log"
    note: str | None = None


class ContingencyResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: ContingencyParams
    row_labels: list[str]
    column_labels: list[str]
    counts: list[list[int]]
    row_totals: list[int]
    column_totals: list[int]
    grand_total: int
    expected: list[list[float]] | None = None
    chi_square: ChiSquareResult
    fisher_exact: FisherExactResult
    odds_ratio: EffectEstimate
    relative_risk: EffectEstimate
    checks: list[AssumptionCheck]
    summary: str


__all__ = [
    "ChiSquareResult",
    "ContingencyColumn",
    "ContingencyInput",
    "ContingencyInputError",
    "ContingencyParams",
    "ContingencyResult",
    "EffectEstimate",
    "EffectMethod",
    "FisherExactResult",
]
