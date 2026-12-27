"""Pydantic models for ROC curve analyses."""

from __future__ import annotations

from pydantic import BaseModel, Field, model_validator

from app.stats.common import AssumptionCheck


class RocInputError(ValueError):
    """Raised when a table cannot be used for a ROC analysis."""


class RocColumn(BaseModel):
    title: str
    role: str = "value"
    group: str | None = None


class RocParams(BaseModel):
    positive_group: int = Field(default=1, ge=0)
    negative_group: int = Field(default=0, ge=0)
    alpha: float = Field(default=0.05, gt=0.0, lt=1.0)
    confidence_level: float = Field(default=0.95, gt=0.0, lt=1.0)

    @model_validator(mode="after")
    def _validate_distinct_groups(self) -> RocParams:
        if self.positive_group == self.negative_group:
            raise ValueError("Choose two different groups for Positive and Negative.")
        return self


class RocInput(BaseModel):
    table_id: int
    table_name: str
    kind: str
    columns: list[RocColumn]
    rows: list[list[str | None]]


class RocGroup(BaseModel):
    group_index: int
    title: str
    column_indices: list[int]
    n: int
    missing: int
    non_numeric: int


class RocPoint(BaseModel):
    threshold: float | None = None
    sensitivity: float
    specificity: float


class RocResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: RocParams
    groups: list[RocGroup]
    negative_group: RocGroup
    positive_group: RocGroup
    available: bool
    auc: float | None = None
    standard_error: float | None = None
    ci_lower: float | None = None
    ci_upper: float | None = None
    z: float | None = None
    p_value: float | None = None
    points: list[RocPoint] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
    checks: list[AssumptionCheck]
    summary: str


__all__ = [
    "RocColumn",
    "RocGroup",
    "RocInput",
    "RocInputError",
    "RocParams",
    "RocPoint",
    "RocResult",
]
