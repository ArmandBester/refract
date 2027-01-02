"""Pydantic models for correlation power and sample size."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.stats.common import AssumptionCheck

PowerCorrelationAlternative = Literal["two_sided", "less", "greater"]


class PowerCorrelationParams(BaseModel):
    effect_size: float = Field(gt=-1.0, lt=1.0)
    alternative: PowerCorrelationAlternative = "two_sided"
    alpha: float = Field(default=0.05, gt=0.0, lt=1.0)
    n: float | None = Field(default=None, gt=0.0)
    power: float | None = Field(default=None, gt=0.0, lt=1.0)


class PowerCorrelationResult(BaseModel):
    solved_for: Literal["n", "power"]
    alternative: PowerCorrelationAlternative
    alpha: float
    effect_size: float
    n: float | None = None
    power: float | None = None
    critical_value: float | None = None
    checks: list[AssumptionCheck] = Field(default_factory=list)
    summary: str = ""


__all__ = ["PowerCorrelationAlternative", "PowerCorrelationParams", "PowerCorrelationResult"]