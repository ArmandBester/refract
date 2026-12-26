"""Pydantic models for Cox proportional-hazards regression."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.stats.common import AssumptionCheck


class CoxInputError(ValueError):
    """Raised when a table cannot be used for Cox regression."""


class CoxColumn(BaseModel):
    title: str
    role: str = "covariate"
    group: str | None = None


class CoxParams(BaseModel):
    alpha: float = Field(default=0.05, gt=0.0, lt=1.0)
    confidence_level: float = Field(default=0.95, gt=0.0, lt=1.0)
    ties: Literal["efron", "breslow"] = "efron"


class CoxInput(BaseModel):
    table_id: int
    table_name: str
    kind: str
    columns: list[CoxColumn]
    rows: list[list[str | None]]


class CoxPredictor(BaseModel):
    column: str
    role: Literal["group", "covariate"]
    coding: Literal["categorical", "numeric"]
    levels: list[str] = Field(default_factory=list)
    reference_level: str | None = None


class CoxCoefficient(BaseModel):
    term: str
    column: str
    role: Literal["group", "covariate"]
    level: str | None = None
    reference_level: str | None = None
    coefficient: float
    standard_error: float
    z: float
    p_value: float
    hazard_ratio: float
    ci_lower: float
    ci_upper: float


class CoxOverall(BaseModel):
    statistic: float | None = None
    df: int | None = None
    p_value: float | None = None


class CoxPhTerm(BaseModel):
    term: str
    statistic: float
    df: int
    p_value: float


class CoxPhTestResult(BaseModel):
    available: bool = False
    terms: list[CoxPhTerm] = Field(default_factory=list)
    global_statistic: float | None = None
    global_df: int | None = None
    global_p_value: float | None = None
    note: str | None = None


class CoxResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: CoxParams
    available: bool
    note: str | None = None
    n_subjects: int = 0
    n_events: int = 0
    n_excluded: int = 0
    predictors: list[CoxPredictor] = Field(default_factory=list)
    coefficients: list[CoxCoefficient] = Field(default_factory=list)
    log_likelihood: float | None = None
    null_log_likelihood: float | None = None
    aic: float | None = None
    overall: CoxOverall = Field(default_factory=CoxOverall)
    ph_test: CoxPhTestResult = Field(default_factory=CoxPhTestResult)
    notes: list[str] = Field(default_factory=list)
    checks: list[AssumptionCheck] = Field(default_factory=list)
    summary: str = ""


__all__ = [
    "CoxCoefficient",
    "CoxColumn",
    "CoxInput",
    "CoxInputError",
    "CoxOverall",
    "CoxParams",
    "CoxPhTerm",
    "CoxPhTestResult",
    "CoxPredictor",
    "CoxResult",
]
