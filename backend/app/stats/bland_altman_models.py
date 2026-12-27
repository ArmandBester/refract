"""Pydantic models for Bland-Altman agreement analysis."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.stats.common import AssumptionCheck


class BlandAltmanInputError(ValueError):
    """Raised when a table cannot be used for a Bland-Altman analysis."""


class BlandAltmanParams(BaseModel):
    confidence_level: float = Field(default=0.95, gt=0.0, lt=1.0)
    alpha: float = Field(default=0.05, gt=0.0, lt=1.0)


class BlandAltmanColumn(BaseModel):
    title: str
    role: str = "value"


class BlandAltmanInput(BaseModel):
    table_id: int
    table_name: str
    kind: str
    columns: list[BlandAltmanColumn]
    rows: list[list[str | None]]


class BlandAltmanPoint(BaseModel):
    row_index: int
    mean: float
    difference: float


class BlandAltmanResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: BlandAltmanParams
    x_column_index: int
    x_column_title: str
    y_column_index: int
    y_column_title: str
    n_pairs: int
    missing_pairs: int
    non_numeric_pairs: int
    available: bool
    bias: float | None = None
    sd_differences: float | None = None
    bias_standard_error: float | None = None
    bias_ci_lower: float | None = None
    bias_ci_upper: float | None = None
    bias_t: float | None = None
    bias_df: int | None = None
    bias_p_value: float | None = None
    lower_loa: float | None = None
    upper_loa: float | None = None
    lower_loa_ci_lower: float | None = None
    lower_loa_ci_upper: float | None = None
    upper_loa_ci_lower: float | None = None
    upper_loa_ci_upper: float | None = None
    proportional_available: bool = False
    proportional_slope: float | None = None
    proportional_intercept: float | None = None
    proportional_slope_standard_error: float | None = None
    proportional_slope_ci_lower: float | None = None
    proportional_slope_ci_upper: float | None = None
    proportional_t: float | None = None
    proportional_df: int | None = None
    proportional_p_value: float | None = None
    points: list[BlandAltmanPoint] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
    checks: list[AssumptionCheck]
    summary: str


__all__ = [
    "BlandAltmanColumn",
    "BlandAltmanInput",
    "BlandAltmanInputError",
    "BlandAltmanParams",
    "BlandAltmanPoint",
    "BlandAltmanResult",
]
