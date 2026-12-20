"""Pydantic models for the ROUT outlier analysis."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.stats.common import AssumptionCheck


class RoutInputError(ValueError):
    """Raised when a table cannot be used for the ROUT analysis."""


class RoutParams(BaseModel):
    q: float = Field(default=0.01, gt=0.0, lt=1.0)


class RoutInput(BaseModel):
    table_id: int
    table_name: str
    kind: str
    column_titles: list[str]
    rows: list[list[str | None]]


class RoutPoint(BaseModel):
    row_index: int
    value: float
    residual: float | None = None
    tested: bool
    t_ratio: float | None = None
    p_value: float | None = None
    threshold: float | None = None
    is_outlier: bool = False


class RoutColumnResult(BaseModel):
    column_index: int
    title: str
    n: int
    missing: int
    non_numeric: int
    available: bool
    q: float
    robust_center: float | None = None
    rsdr: float | None = None
    df: int | None = None
    points: list[RoutPoint] = Field(default_factory=list)
    outlier_count: int = 0
    trimmed_n: int = 0
    trimmed_mean: float | None = None
    trimmed_sd: float | None = None
    trimmed_sem: float | None = None
    note: str | None = None
    notes: list[str] = Field(default_factory=list)


class RoutResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: RoutParams
    columns: list[RoutColumnResult]
    checks: list[AssumptionCheck]
    summary: str


__all__ = [
    "RoutColumnResult",
    "RoutInput",
    "RoutInputError",
    "RoutParams",
    "RoutPoint",
    "RoutResult",
]
