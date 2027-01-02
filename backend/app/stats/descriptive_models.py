from __future__ import annotations

from pydantic import BaseModel, Field

from app.stats.common import AssumptionCheck, NormalityTest
from app.stats.common import CheckStatus as CheckStatus


class DescriptiveInputError(ValueError):
    """Raised when the table cannot be used for descriptive statistics."""


class DescriptiveParams(BaseModel):
    confidence_level: float = Field(default=0.95, gt=0.0, lt=1.0)
    frequency_bins: int = Field(default=10, ge=1, le=200)
    alpha: float = Field(default=0.05, gt=0.0, lt=1.0)


class DescriptiveInput(BaseModel):
    table_id: int
    table_name: str
    kind: str
    entry_mode: str = "raw"
    summary_sd_kind: str | None = None
    column_titles: list[str]
    rows: list[list[str | None]]


class FrequencyBin(BaseModel):
    lower: float
    upper: float
    count: int


class QQPoint(BaseModel):
    theoretical: float
    sample: float


class CriticalValue(BaseModel):
    significance: float
    value: float


class AndersonDarlingResult(BaseModel):
    available: bool
    statistic: float | None = None
    critical_values: list[CriticalValue] = Field(default_factory=list)
    note: str | None = None


class GrubbsResult(BaseModel):
    available: bool
    statistic: float | None = None
    alpha: float
    critical_value: float | None = None
    p_value: float | None = None
    is_outlier: bool | None = None
    row_index: int | None = None
    value: float | None = None
    note: str | None = None


class ColumnStats(BaseModel):
    column_index: int
    title: str
    n: int
    missing: int
    non_numeric: int
    min: float | None = None
    q1: float | None = None
    median: float | None = None
    q3: float | None = None
    max: float | None = None
    mean: float | None = None
    sd: float | None = None
    sem: float | None = None
    ci_lower: float | None = None
    ci_upper: float | None = None
    cv_percent: float | None = None
    skewness: float | None = None
    kurtosis: float | None = None
    geometric_mean: float | None = None
    frequency: list[FrequencyBin]
    qq: list[QQPoint]
    shapiro_wilk: NormalityTest
    d_agostino_k2: NormalityTest
    anderson_darling: AndersonDarlingResult
    kolmogorov_smirnov: NormalityTest
    grubbs: GrubbsResult
    notes: list[str]


class DescriptiveResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: DescriptiveParams
    columns: list[ColumnStats]
    checks: list[AssumptionCheck]
    summary: str


__all__ = [
    "AndersonDarlingResult",
    "AssumptionCheck",
    "CheckStatus",
    "ColumnStats",
    "CriticalValue",
    "DescriptiveInput",
    "DescriptiveInputError",
    "DescriptiveParams",
    "DescriptiveResult",
    "FrequencyBin",
    "GrubbsResult",
    "NormalityTest",
    "QQPoint",
]
