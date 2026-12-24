"""Models and shared helpers used by statistical analyses.

Shapiro-Wilk normality and Bartlett homogeneity helpers live here so
multiple-comparison analyses reuse the same validated implementations.
"""

from __future__ import annotations

import math
import warnings
from dataclasses import dataclass
from typing import Literal

import numpy as np
from pydantic import BaseModel, Field
from scipy import stats

CheckStatus = Literal["passed", "warning", "failed", "not_applicable"]


class AssumptionCheck(BaseModel):
    name: str
    status: CheckStatus
    detail: str


class ResidualDiagnostics(BaseModel):
    shapiro_wilk_statistic: float | None = None
    shapiro_wilk_p_value: float | None = None
    runs: int | None = None
    expected_runs: float | None = None
    runs_z: float | None = None
    runs_p_value: float | None = None
    residuals: list[float] = Field(default_factory=list)


class ResidualPoint(BaseModel):
    x: float
    fitted: float
    residual: float
    standardized_residual: float | None = None


class RankDifferenceCI(BaseModel):
    """Returned confidence interval for a rank mean difference."""

    ci_lower: float | None = None
    ci_upper: float | None = None


class NormalityTest(BaseModel):
    available: bool
    statistic: float | None = None
    p_value: float | None = None
    note: str | None = None


class BartlettResult(BaseModel):
    available: bool
    statistic: float | None = None
    df: int | None = None
    p_value: float | None = None
    note: str | None = None


@dataclass(frozen=True)
class RunsTestResult:
    """Sign-based runs test values for a residual sequence."""

    runs: int | None = None
    expected_runs: float | None = None
    runs_z: float | None = None
    p_value: float | None = None


def sign_runs_test(residuals: list[float]) -> RunsTestResult:
    """Run the sign-based runs test, ignoring zero residuals."""
    signs = [1 if residual > 0 else -1 for residual in residuals if residual != 0]
    if len(signs) < 2:
        return RunsTestResult()
    runs = 1 + sum(1 for i in range(1, len(signs)) if signs[i] != signs[i - 1])
    n_pos = sum(1 for sign in signs if sign > 0)
    n_neg = len(signs) - n_pos
    if n_pos == 0 or n_neg == 0:
        return RunsTestResult(runs=runs)
    total = n_pos + n_neg
    two_pn = 2.0 * n_pos * n_neg
    expected_runs = two_pn / total + 1.0
    variance = two_pn * (two_pn - total) / (total**2 * (total - 1))
    if variance <= 0:
        return RunsTestResult(runs=runs, expected_runs=expected_runs)
    runs_z = (runs - expected_runs) / math.sqrt(variance)
    runs_p = float(2.0 * stats.norm.sf(abs(runs_z)))
    return RunsTestResult(
        runs=runs,
        expected_runs=expected_runs,
        runs_z=runs_z,
        p_value=runs_p,
    )


def shapiro_wilk(values: np.ndarray) -> NormalityTest:
    """Run a descriptive Shapiro-Wilk test on numeric values (usually scaled)."""
    n = values.size
    if n < 3:
        return NormalityTest(available=False, note="Requires at least 3 numeric values")
    if float(np.std(values, ddof=1)) == 0:
        return NormalityTest(
            available=False,
            note="All values are identical; normality test is not meaningful",
        )
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        try:
            result = stats.shapiro(values)
        except ValueError:
            return NormalityTest(available=False, note="Shapiro-Wilk is not computable")
    statistic = float(result.statistic)
    p_value = float(result.pvalue)
    if not (math.isfinite(statistic) and math.isfinite(p_value)):
        return NormalityTest(available=False, note="Shapiro-Wilk is not computable")
    return NormalityTest(
        available=True,
        statistic=statistic,
        p_value=min(1.0, max(0.0, p_value)),
    )


def bartlett_homogeneity(values: list[np.ndarray]) -> BartlettResult:
    """Run Bartlett's test of equal variances on scaled group values."""
    if len(values) < 2:
        return BartlettResult(available=False, note="At least two groups are required")
    counts = [int(value.size) for value in values]
    if any(count < 2 for count in counts):
        return BartlettResult(
            available=False,
            note="Requires at least 2 numeric values in every group",
        )
    variances = [float(np.var(value, ddof=1)) for value in values]
    if any(not math.isfinite(value) or value <= 0.0 for value in variances):
        return BartlettResult(
            available=False,
            note="Bartlett's test requires nonzero variance in every group",
        )
    k = len(values)
    total = sum(counts)
    pooled = sum(
        (count - 1) * variance for count, variance in zip(counts, variances, strict=True)
    ) / (total - k)
    if pooled <= 0.0 or not math.isfinite(pooled):
        return BartlettResult(
            available=False,
            note="Bartlett's test is not computable for these data",
        )
    numerator = (total - k) * math.log(pooled) - sum(
        (count - 1) * math.log(variance) for count, variance in zip(counts, variances, strict=True)
    )
    correction = 1.0 + (1.0 / (3.0 * (k - 1))) * (
        sum(1.0 / (count - 1) for count in counts) - 1.0 / (total - k)
    )
    statistic = numerator / correction
    if not math.isfinite(statistic) or correction <= 0.0:
        return BartlettResult(
            available=False,
            note="Bartlett's test is not computable for these data",
        )
    p_value = float(stats.chi2.sf(statistic, k - 1))
    return BartlettResult(
        available=True,
        statistic=statistic,
        df=k - 1,
        p_value=p_value if math.isfinite(p_value) else None,
    )


__all__ = [
    "AssumptionCheck",
    "BartlettResult",
    "CheckStatus",
    "NormalityTest",
    "ResidualDiagnostics",
    "RunsTestResult",
    "bartlett_homogeneity",
    "shapiro_wilk",
    "sign_runs_test",
]
