"""Pydantic models for one-way repeated-measures ANOVA."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.stats.common import AssumptionCheck, NormalityTest


class RepeatedMeasuresAnovaInputError(ValueError):
    """Raised when a table cannot be used for repeated-measures ANOVA."""


class RepeatedMeasuresAnovaColumn(BaseModel):
    title: str
    role: str = "value"
    group: str | None = None


class RepeatedMeasuresAnovaParams(BaseModel):
    alpha: float = Field(default=0.05, gt=0.0, lt=1.0)


class RepeatedMeasuresAnovaInput(BaseModel):
    table_id: int
    table_name: str
    kind: str
    columns: list[RepeatedMeasuresAnovaColumn]
    rows: list[list[str | None]]


class RepeatedMeasuresAnovaGroupOption(BaseModel):
    group_index: int
    title: str
    column_index: int


class RepeatedMeasuresAnovaRows(BaseModel):
    total_rows: int
    subjects_used: int
    excluded_rows: int
    excluded_missing_cells: int
    excluded_non_numeric_cells: int


class RepeatedMeasuresAnovaGroupSummary(BaseModel):
    group_index: int
    title: str
    column_index: int
    n: int
    missing: int
    non_numeric: int
    mean: float | None = None
    sd: float | None = None
    median: float | None = None
    q1: float | None = None
    q3: float | None = None
    iqr: float | None = None
    normality: NormalityTest
    notes: list[str] = Field(default_factory=list)


class RepeatedMeasuresAnovaEffect(BaseModel):
    source: str
    ss: float | None = None
    df: int | None = None
    ms: float | None = None
    statistic: float | None = None
    p_value: float | None = None
    partial_eta_squared: float | None = None


class RepeatedMeasuresAnovaSphericity(BaseModel):
    available: bool
    mauchly_available: bool = False
    mauchly_w: float | None = None
    mauchly_df: int | None = None
    mauchly_p_value: float | None = None
    greenhouse_geisser_epsilon: float | None = None
    greenhouse_geisser_df1: float | None = None
    greenhouse_geisser_df2: float | None = None
    greenhouse_geisser_p_value: float | None = None
    huynh_feldt_epsilon: float | None = None
    huynh_feldt_df1: float | None = None
    huynh_feldt_df2: float | None = None
    huynh_feldt_p_value: float | None = None
    note: str | None = None


class RepeatedMeasuresAnovaOmnibus(BaseModel):
    available: bool
    statistic: float | None = None
    df1: int | None = None
    df2: int | None = None
    p_value: float | None = None
    partial_eta_squared: float | None = None
    subjects: int
    num_groups: int
    note: str | None = None


class RepeatedMeasuresAnovaResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: RepeatedMeasuresAnovaParams
    groups: list[RepeatedMeasuresAnovaGroupOption]
    rows: RepeatedMeasuresAnovaRows
    group_summaries: list[RepeatedMeasuresAnovaGroupSummary]
    effects: list[RepeatedMeasuresAnovaEffect]
    residual_normality: NormalityTest
    sphericity: RepeatedMeasuresAnovaSphericity
    omnibus: RepeatedMeasuresAnovaOmnibus
    checks: list[AssumptionCheck]
    summary: str


__all__ = [
    "RepeatedMeasuresAnovaColumn",
    "RepeatedMeasuresAnovaEffect",
    "RepeatedMeasuresAnovaGroupOption",
    "RepeatedMeasuresAnovaGroupSummary",
    "RepeatedMeasuresAnovaInput",
    "RepeatedMeasuresAnovaInputError",
    "RepeatedMeasuresAnovaOmnibus",
    "RepeatedMeasuresAnovaParams",
    "RepeatedMeasuresAnovaResult",
    "RepeatedMeasuresAnovaRows",
    "RepeatedMeasuresAnovaSphericity",
]
