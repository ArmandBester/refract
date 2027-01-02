"""Pydantic models for ANOVA power and sample size."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.stats.common import AssumptionCheck


class PowerAnovaParams(BaseModel):
    groups: int = Field(ge=2)
    effect_size: float = Field(gt=0.0)
    alpha: float = Field(default=0.05, gt=0.0, lt=1.0)
    n: float | None = Field(default=None, gt=0.0)
    power: float | None = Field(default=None, gt=0.0, lt=1.0)


class PowerAnovaResult(BaseModel):
    solved_for: Literal["n", "power"]
    groups: int
    effect_size: float
    alpha: float
    n: float | None = None
    power: float | None = None
    df_between: float | None = None
    df_within: float | None = None
    ncp: float | None = None
    critical_value: float | None = None
    checks: list[AssumptionCheck] = Field(default_factory=list)
    summary: str = ""


__all__ = ["PowerAnovaParams", "PowerAnovaResult"]
