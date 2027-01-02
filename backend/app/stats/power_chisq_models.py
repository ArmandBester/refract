"""Pydantic models for chi-square power and sample size."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.stats.common import AssumptionCheck


class PowerChiSquareParams(BaseModel):
    effect_size: float = Field(gt=0.0)
    df: int = Field(ge=1)
    alpha: float = Field(default=0.05, gt=0.0, lt=1.0)
    n: float | None = Field(default=None, gt=0.0)
    power: float | None = Field(default=None, gt=0.0, lt=1.0)


class PowerChiSquareResult(BaseModel):
    solved_for: Literal["n", "power"]
    effect_size: float
    alpha: float
    df: int
    n: float | None = None
    power: float | None = None
    critical_value: float | None = None
    ncp: float | None = None
    notes: list[str] = Field(default_factory=list)
    checks: list[AssumptionCheck] = Field(default_factory=list)
    summary: str = ""


__all__ = ["PowerChiSquareParams", "PowerChiSquareResult"]
