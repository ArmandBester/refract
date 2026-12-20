"""Models shared by every statistical analysis."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

CheckStatus = Literal["passed", "warning", "failed", "not_applicable"]


class AssumptionCheck(BaseModel):
    name: str
    status: CheckStatus
    detail: str


class NormalityTest(BaseModel):
    available: bool
    statistic: float | None = None
    p_value: float | None = None
    note: str | None = None


__all__ = ["AssumptionCheck", "CheckStatus", "NormalityTest"]
