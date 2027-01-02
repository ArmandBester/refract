"""Pydantic models for t-test power and sample size."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.stats.common import AssumptionCheck

PowerTTestType = Literal["one_sample", "paired", "two_sample"]
PowerTTestAlternative = Literal["two_sided", "less", "greater"]


class PowerTTestParams(BaseModel):
    test_type: PowerTTestType = "two_sample"
    alternative: PowerTTestAlternative = "two_sided"
    alpha: float = Field(default=0.05, gt=0.0, lt=1.0)
    effect_size: float = Field(..., gt=0.0)
    n: float | None = Field(default=None, gt=0.0)
    power: float | None = Field(default=None, gt=0.0, lt=1.0)
    strict: bool = False


class PowerTTestResult(BaseModel):
    solved_for: str
    test_type: PowerTTestType
    alternative: PowerTTestAlternative
    alpha: float
    effect_size: float
    n: float | None = None
    power: float | None = None
    df: float | None = None
    ncp: float | None = None
    critical_value: float | None = None
    notes: list[str] = Field(default_factory=list)
    checks: list[AssumptionCheck] = Field(default_factory=list)
    summary: str = ""
