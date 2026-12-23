"""Pydantic models for repeated-measures two-way ANOVA (mixed design)."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.stats.common import AssumptionCheck, NormalityTest


class RepeatedMeasuresTwoWayAnovaInputError(ValueError):
    """Raised when a table cannot be used for repeated-measures two-way ANOVA."""


class RepeatedMeasuresTwoWayAnovaColumn(BaseModel):
    title: str
    role: str = "value"
    group: str | None = None


class RepeatedMeasuresTwoWayAnovaParams(BaseModel):
    alpha: float = Field(default=0.05, gt=0.0, lt=1.0)


class RepeatedMeasuresTwoWayAnovaInput(BaseModel):
    table_id: int
    table_name: str
    kind: str
    columns: list[RepeatedMeasuresTwoWayAnovaColumn]
    rows: list[list[str | None]]


class RepeatedMeasuresTwoWayAnovaGroupOption(BaseModel):
    factor_a_index: int
    title: str
    column_indices: list[int]


class RepeatedMeasuresTwoWayAnovaRowsGroup(BaseModel):
    factor_a_index: int
    title: str
    total_rows: int
    subjects_used: int
    excluded_rows: int
    excluded_missing_cells: int
    excluded_non_numeric_cells: int


class RepeatedMeasuresTwoWayAnovaRows(BaseModel):
    total_rows: int
    subjects_used: int
    excluded_rows: int
    excluded_missing_cells: int
    excluded_non_numeric_cells: int
    groups: list[RepeatedMeasuresTwoWayAnovaRowsGroup]


class RepeatedMeasuresTwoWayAnovaCellSummary(BaseModel):
    factor_a_index: int
    factor_a_level: str
    factor_b_index: int
    factor_b_level: str
    n: int
    missing: int = 0
    non_numeric: int = 0
    mean: float | None = None
    sd: float | None = None
    notes: list[str] = Field(default_factory=list)


class RepeatedMeasuresTwoWayAnovaEffect(BaseModel):
    source: str
    stratum: str
    ss: float | None = None
    df: int | None = None
    ms: float | None = None
    statistic: float | None = None
    p_value: float | None = None
    partial_eta_squared: float | None = None
    note: str | None = None


class RepeatedMeasuresTwoWayAnovaSphericityCorrection(BaseModel):
    epsilon: float | None = None
    df2: float | None = None
    factor_b_df1: float | None = None
    factor_b_p_value: float | None = None
    interaction_df1: float | None = None
    interaction_p_value: float | None = None


class RepeatedMeasuresTwoWayAnovaSphericity(BaseModel):
    available: bool
    mauchly_available: bool = False
    mauchly_w: float | None = None
    mauchly_df: int | None = None
    mauchly_p_value: float | None = None
    greenhouse_geisser: RepeatedMeasuresTwoWayAnovaSphericityCorrection = Field(
        default_factory=RepeatedMeasuresTwoWayAnovaSphericityCorrection
    )
    huynh_feldt: RepeatedMeasuresTwoWayAnovaSphericityCorrection = Field(
        default_factory=RepeatedMeasuresTwoWayAnovaSphericityCorrection
    )
    note: str | None = None


class RepeatedMeasuresTwoWayAnovaResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: RepeatedMeasuresTwoWayAnovaParams
    factor_a_levels: list[str]
    factor_b_levels: list[str]
    groups: list[RepeatedMeasuresTwoWayAnovaGroupOption]
    rows: RepeatedMeasuresTwoWayAnovaRows
    factor_a_means: list[float | None] = Field(default_factory=list)
    factor_b_means: list[float | None] = Field(default_factory=list)
    cell_summaries: list[RepeatedMeasuresTwoWayAnovaCellSummary]
    effects: list[RepeatedMeasuresTwoWayAnovaEffect]
    residual_normality: NormalityTest
    sphericity: RepeatedMeasuresTwoWayAnovaSphericity
    checks: list[AssumptionCheck]
    summary: str


__all__ = [
    "RepeatedMeasuresTwoWayAnovaCellSummary",
    "RepeatedMeasuresTwoWayAnovaColumn",
    "RepeatedMeasuresTwoWayAnovaEffect",
    "RepeatedMeasuresTwoWayAnovaGroupOption",
    "RepeatedMeasuresTwoWayAnovaInput",
    "RepeatedMeasuresTwoWayAnovaInputError",
    "RepeatedMeasuresTwoWayAnovaParams",
    "RepeatedMeasuresTwoWayAnovaResult",
    "RepeatedMeasuresTwoWayAnovaRows",
    "RepeatedMeasuresTwoWayAnovaRowsGroup",
    "RepeatedMeasuresTwoWayAnovaSphericity",
    "RepeatedMeasuresTwoWayAnovaSphericityCorrection",
]
