"""One-sample t and Wilcoxon signed-rank tests for Column tables.

The Wilcoxon implementation follows R's ``wilcox.test`` (R >= 4.6): the exact
conditional distribution over the observed mid-ranks is used for ``n < 50``, and
the normal approximation with continuity correction and tie correction otherwise.
See ``docs/stats/one-sample.md`` for formulas and validation notes.
"""

from __future__ import annotations

import math
import warnings

import numpy as np
from scipy import stats

from app.stats.column_data import parse_numeric_column, power_of_two_scale
from app.stats.common import NormalityTest
from app.stats.one_sample_checks import build_checks
from app.stats.one_sample_models import (
    OneSampleColumnResult,
    OneSampleInput,
    OneSampleInputError,
    OneSampleParams,
    OneSampleResult,
    TTestResult,
    WilcoxonResult,
)
from app.stats.one_sample_summary import summarize_one_sample
from app.stats.one_sample_wilcoxon import compute_wilcoxon_test

__all__ = [
    "OneSampleColumnResult",
    "OneSampleInput",
    "OneSampleInputError",
    "OneSampleParams",
    "OneSampleResult",
    "TTestResult",
    "WilcoxonResult",
    "compute_one_sample",
    "summarize_one_sample",
]

# R's wilcox.test uses the exact distribution when n < 50.
_EXACT_MAX_N = 50
# Computing all Walsh averages is quadratic; skip the Hodges-Lehmann estimate for
# very large columns so a request cannot exhaust memory.
_HL_MAX_N = 2000
_EPS = 10 * np.finfo(float).eps


def _scale(values: list[float], null_value: float) -> float:
    max_absolute = max([abs(value) for value in values] + [abs(null_value)])
    return power_of_two_scale(max_absolute)


def _finite_or_none(value: float) -> float | None:
    return value if math.isfinite(value) else None


def _rescale(value: float | None, scale: float) -> float | None:
    if value is None:
        return None
    return _finite_or_none(value * scale)


def _normality(values: np.ndarray) -> NormalityTest:
    n = values.size
    if n < 3:
        return NormalityTest(available=False, note="Requires at least 3 numeric values")
    if float(np.std(values, ddof=1)) == 0:
        return NormalityTest(
            available=False, note="All values are identical; normality test is not meaningful"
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
    return NormalityTest(available=True, statistic=statistic, p_value=min(1.0, max(0.0, p_value)))


def _t_test(values: np.ndarray, null_value: float, params: OneSampleParams) -> TTestResult:
    n = values.size
    if n < 2:
        return TTestResult(available=False, note="Requires at least 2 numeric values")
    mean = float(np.mean(values))
    sd = float(np.std(values, ddof=1))
    if sd == 0 or not math.isfinite(sd):
        return TTestResult(
            available=False, note="All values are identical; the t statistic is undefined"
        )
    sem = sd / math.sqrt(n)
    statistic = (mean - null_value) / sem
    df = n - 1
    if params.alternative == "two-sided":
        p_value = 2.0 * float(stats.t.sf(abs(statistic), df))
    elif params.alternative == "greater":
        p_value = float(stats.t.sf(statistic, df))
    else:
        p_value = float(stats.t.cdf(statistic, df))
    difference = mean - null_value
    alpha = 1.0 - params.confidence_level
    if params.alternative == "two-sided":
        critical = float(stats.t.ppf(1.0 - alpha / 2.0, df))
        half_width = critical * sem
        ci_lower: float | None = difference - half_width
        ci_upper: float | None = difference + half_width
    elif params.alternative == "greater":
        critical = float(stats.t.ppf(1.0 - alpha, df))
        ci_lower = difference - critical * sem
        ci_upper = None
    else:
        critical = float(stats.t.ppf(1.0 - alpha, df))
        ci_lower = None
        ci_upper = difference + critical * sem
    return TTestResult(
        available=True,
        statistic=statistic,
        df=df,
        p_value=min(1.0, max(0.0, p_value)),
        mean_difference=difference,
        ci_lower=_finite_or_none(ci_lower) if ci_lower is not None else None,
        ci_upper=_finite_or_none(ci_upper) if ci_upper is not None else None,
        effect_size=_finite_or_none(difference / sd),
    )


def _analyze_column(
    column_index: int, title: str, rows: list[list[str | None]], params: OneSampleParams
) -> OneSampleColumnResult:
    parsed = parse_numeric_column(rows, column_index)
    values = np.asarray(parsed.values, dtype=float)
    n = values.size
    notes: list[str] = []
    if parsed.non_numeric:
        notes.append(f"{parsed.non_numeric} non-numeric or non-finite cell(s) were ignored.")

    if n == 0:
        unavailable_t = TTestResult(available=False, note="No numeric values")
        unavailable_w = WilcoxonResult(available=False, note="No numeric values")
        return OneSampleColumnResult(
            column_index=column_index,
            title=title,
            n=0,
            missing=parsed.missing,
            non_numeric=parsed.non_numeric,
            normality=NormalityTest(available=False, note="No numeric values"),
            t_test=unavailable_t if params.test == "t" else None,
            wilcoxon=unavailable_w if params.test == "wilcoxon" else None,
            notes=notes,
        )

    scale = _scale(parsed.values, params.null_value)
    scaled = values / scale
    scaled_null = params.null_value / scale
    mean = float(np.mean(scaled)) * scale
    sd = float(np.std(scaled, ddof=1)) * scale if n >= 2 else None
    median = float(np.median(scaled)) * scale

    if params.test == "t":
        t_result = _t_test(scaled, scaled_null, params)
        wilcoxon_result = None
        if not t_result.available:
            notes.append(f"One-sample t test unavailable: {t_result.note}.")
        else:
            t_result.mean_difference = _rescale(t_result.mean_difference, scale)
            t_result.ci_lower = _rescale(t_result.ci_lower, scale)
            t_result.ci_upper = _rescale(t_result.ci_upper, scale)
    else:
        t_result = None
        wilcoxon_result = compute_wilcoxon_test(scaled, scaled_null, params)
        if not wilcoxon_result.available:
            notes.append(f"Wilcoxon test unavailable: {wilcoxon_result.note}.")
        # Report the estimate and interval back in the original units.
        wilcoxon_result.pseudo_median = _rescale(wilcoxon_result.pseudo_median, scale)
        wilcoxon_result.ci_lower = _rescale(wilcoxon_result.ci_lower, scale)
        wilcoxon_result.ci_upper = _rescale(wilcoxon_result.ci_upper, scale)

    return OneSampleColumnResult(
        column_index=column_index,
        title=title,
        n=n,
        missing=parsed.missing,
        non_numeric=parsed.non_numeric,
        mean=_finite_or_none(mean),
        sd=_finite_or_none(sd) if sd is not None else None,
        median=_finite_or_none(median),
        normality=_normality(scaled),
        t_test=t_result,
        wilcoxon=wilcoxon_result,
        notes=notes,
    )


def compute_one_sample(data: OneSampleInput, params: OneSampleParams) -> OneSampleResult:
    """Run the selected one-sample test for every column of a Column table."""
    if data.kind != "column":
        raise OneSampleInputError("One-sample tests are supported for Column tables.")
    if not data.column_titles:
        raise OneSampleInputError("The table has no columns.")
    columns = [
        _analyze_column(index, title, data.rows, params)
        for index, title in enumerate(data.column_titles)
    ]
    return OneSampleResult(
        table_id=data.table_id,
        table_name=data.table_name,
        kind=data.kind,
        params=params,
        columns=columns,
        checks=build_checks(params, columns),
        summary=summarize_one_sample(params, columns),
    )
