"""Pydantic models for area-under-the-curve analysis on XY tables."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.stats.common import AssumptionCheck


class AreaUnderCurveColumn(BaseModel):
    title: str
    role: str = "value"


class AreaUnderCurveParams(BaseModel):
    baseline: float = 0.0
    x_from: float | None = None
    x_to: float | None = None
    interpolate_boundaries: bool = False
    normalize: bool = False
    bootstrap_replicates: int = Field(default=0, ge=0, le=10000)
    bootstrap_seed: int = 0
    confidence_level: float = Field(default=0.95, gt=0.0, lt=1.0)


class AreaUnderCurveInput(BaseModel):
    table_id: int
    table_name: str
    kind: str
    columns: list[AreaUnderCurveColumn]
    rows: list[list[str | None]]


class AreaUnderCurveInputError(ValueError):
    """Raised when a table cannot be used for area-under-the-curve analysis."""


class AreaUnderCurveYResult(BaseModel):
    column_index: int
    title: str
    n_pairs: int
    missing_pairs: int
    non_numeric_pairs: int
    auc: float
    points: list[tuple[float, float]] = Field(default_factory=list)
    auc_ci_lower: float | None = None
    auc_ci_upper: float | None = None
    auc_p_value: float | None = None
    normalized_auc: float | None = None


class AreaUnderCurveResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: AreaUnderCurveParams
    x_column_index: int
    x_column_title: str
    y_results: list[AreaUnderCurveYResult]
    checks: list[AssumptionCheck] = Field(default_factory=list)
    summary: str = ""


__all__ = [
    "AreaUnderCurveColumn",
    "AreaUnderCurveInput",
    "AreaUnderCurveInputError",
    "AreaUnderCurveParams",
    "AreaUnderCurveResult",
    "AreaUnderCurveYResult",
]
