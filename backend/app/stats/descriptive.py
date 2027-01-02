from __future__ import annotations

import math
import warnings

import numpy as np
from scipy import stats

from app.stats.column_data import parse_numeric_column
from app.stats.descriptive_checks import build_checks
from app.stats.descriptive_models import (
    AndersonDarlingResult,
    AssumptionCheck,
    CheckStatus,
    ColumnStats,
    CriticalValue,
    DescriptiveInput,
    DescriptiveInputError,
    DescriptiveParams,
    DescriptiveResult,
    FrequencyBin,
    GrubbsResult,
    NormalityTest,
    QQPoint,
)
from app.stats.descriptive_summary import summarize_descriptive
from app.stats.summary_entry import SummaryColumn, parse_summary_columns

__all__ = [
    "AndersonDarlingResult",
    "AssumptionCheck",
    "CheckStatus",
    "ColumnStats",
    "CriticalValue",
    "DescriptiveInput",
    "DescriptiveInputError",
    "DescriptiveParams",
    "DescriptiveResult",
    "FrequencyBin",
    "GrubbsResult",
    "NormalityTest",
    "QQPoint",
    "compute_descriptive",
    "summarize_descriptive",
]

_AD_NORMAL_AVALS = (0.561, 0.631, 0.752, 0.873, 1.035)
_AD_SIGNIFICANCE = (0.15, 0.10, 0.05, 0.025, 0.01)


def _unavailable_normality(note: str) -> NormalityTest:
    return NormalityTest(available=False, note=note)


def _unavailable_normality_suite(
    note: str,
) -> tuple[NormalityTest, NormalityTest, AndersonDarlingResult, NormalityTest]:
    return (
        _unavailable_normality(note),
        _unavailable_normality(note),
        AndersonDarlingResult(available=False, note=note),
        _unavailable_normality(note),
    )


def _normality_test(statistic: float, p_value: float, note: str | None = None) -> NormalityTest:
    if not (math.isfinite(statistic) and math.isfinite(p_value)):
        return _unavailable_normality("Test statistic is not finite for these data")
    return NormalityTest(
        available=True,
        statistic=statistic,
        p_value=min(1.0, max(0.0, p_value)),
        note=note,
    )


def _frequency(
    scaled_values: np.ndarray, minimum: float, maximum: float, scale: float, bins: int
) -> list[FrequencyBin]:
    if minimum == maximum:
        return [FrequencyBin(lower=minimum, upper=maximum, count=len(scaled_values))]
    scaled_min = float(np.min(scaled_values))
    scaled_max = float(np.max(scaled_values))
    if scaled_min == scaled_max:
        return [FrequencyBin(lower=minimum, upper=maximum, count=len(scaled_values))]
    scaled_edges = np.linspace(scaled_min, scaled_max, bins + 1)
    counts, _ = np.histogram(scaled_values, bins=scaled_edges)
    edges = scaled_edges * scale
    edges[0] = minimum
    edges[-1] = maximum
    return [
        FrequencyBin(lower=float(edges[i]), upper=float(edges[i + 1]), count=int(counts[i]))
        for i in range(bins)
    ]


def _qq_points(values: list[float], constant: bool) -> list[QQPoint]:
    n = len(values)
    if n < 2 or constant:
        return []
    ordered = sorted(values)
    probabilities = np.asarray([(i + 0.5) / n for i in range(n)], dtype=float)
    theoretical = np.asarray(stats.norm.ppf(probabilities), dtype=float)
    return [QQPoint(theoretical=float(theoretical[i]), sample=float(ordered[i])) for i in range(n)]


def _normality_tests(
    values: list[float], standardized: np.ndarray | None, constant: bool
) -> tuple[NormalityTest, NormalityTest, AndersonDarlingResult, NormalityTest]:
    n = len(values)
    if n == 0:
        return _unavailable_normality_suite("No numeric values")
    if n < 3:
        return _unavailable_normality_suite("Requires at least 3 numeric values")
    if constant:
        return _unavailable_normality_suite(
            "All values are identical; normality test is not meaningful"
        )
    if standardized is None or not bool(np.all(np.isfinite(standardized))):
        return _unavailable_normality_suite("Data could not be standardized for normality testing")

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        shapiro = stats.shapiro(standardized)
    shapiro_result = _normality_test(float(shapiro.statistic), float(shapiro.pvalue))
    if not shapiro_result.available:
        shapiro_result.note = "Shapiro-Wilk is not computable for these data"

    if n >= 8:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            normal_test = stats.normaltest(standardized)
        dagostino_result = _normality_test(float(normal_test.statistic), float(normal_test.pvalue))
        if not dagostino_result.available:
            dagostino_result.note = "D'Agostino K² is not computable for these data"
    else:
        dagostino_result = _unavailable_normality("Requires at least 8 numeric values")

    sorted_standardized = np.sort(standardized)
    logcdf = stats.norm.logcdf(sorted_standardized)
    logsf = stats.norm.logsf(sorted_standardized)
    indices = np.arange(1, n + 1)
    a2 = -n - float(np.sum((2 * indices - 1) / n * (logcdf + logsf[::-1])))
    if math.isfinite(a2):
        anderson_result = AndersonDarlingResult(
            available=True,
            statistic=a2,
            critical_values=[
                CriticalValue(
                    significance=significance,
                    value=round(aval / (1.0 + 0.75 / n + 2.25 / (n * n)), 3),
                )
                for aval, significance in zip(_AD_NORMAL_AVALS, _AD_SIGNIFICANCE, strict=True)
            ],
        )
    else:
        anderson_result = AndersonDarlingResult(
            available=False, note="Anderson-Darling statistic is not finite for these data"
        )

    # With ties, R's ks.test switches to the asymptotic p-value; do the same.
    has_ties = len(set(values)) < n
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        ks = stats.kstest(
            standardized,
            stats.norm(loc=0.0, scale=1.0).cdf,
            method="asymp" if has_ties else "auto",
        )
    ks_result = _normality_test(
        float(ks.statistic),
        float(ks.pvalue),
        note="Ties present; asymptotic p-value used" if has_ties else None,
    )
    if not ks_result.available and has_ties:
        ks_result.note = "Ties present; Kolmogorov-Smirnov p-value is not computable"
    return shapiro_result, dagostino_result, anderson_result, ks_result


def _grubbs(
    values: list[float],
    row_indices: list[int],
    standardized: np.ndarray | None,
    constant: bool,
    alpha: float,
) -> GrubbsResult:
    n = len(values)
    if n < 3:
        return GrubbsResult(available=False, alpha=alpha, note="Requires at least 3 numeric values")
    if constant:
        return GrubbsResult(
            available=False,
            alpha=alpha,
            note="All values are identical; Grubbs test is undefined",
        )
    if standardized is None or not bool(np.all(np.isfinite(standardized))):
        return GrubbsResult(
            available=False,
            alpha=alpha,
            note="Grubbs test is not computable for these data",
        )
    deviations = np.abs(standardized)
    local_index = int(np.argmax(deviations))
    statistic = float(deviations[local_index])
    t_critical = float(stats.t.ppf(1 - alpha / (2 * n), n - 2))
    if not math.isfinite(t_critical):
        return GrubbsResult(
            available=False,
            alpha=alpha,
            note="Grubbs critical value is not finite at this alpha",
        )
    critical_value = (
        (n - 1) / math.sqrt(n) * (t_critical / math.hypot(t_critical, math.sqrt(n - 2)))
    )
    if not math.isfinite(critical_value):
        return GrubbsResult(
            available=False,
            alpha=alpha,
            note="Grubbs critical value is not finite at this alpha",
        )
    # G is bounded by (n - 1) / sqrt(n); guard the p-value algebra near that limit.
    if statistic >= (n - 1) / math.sqrt(n):
        p_value = 0.0
    else:
        denominator = (n - 1) ** 2 - statistic * statistic * n
        if denominator <= 0:
            p_value = 0.0
        else:
            t_stat = math.sqrt(statistic * statistic * n * (n - 2) / denominator)
            p_value = min(1.0, 2 * n * float(stats.t.cdf(-abs(t_stat), n - 2)))
    is_outlier = statistic > critical_value
    return GrubbsResult(
        available=True,
        statistic=statistic,
        alpha=alpha,
        critical_value=critical_value,
        p_value=p_value,
        is_outlier=is_outlier,
        row_index=row_indices[local_index],
        value=values[local_index],
    )


def _analyze_column(
    column_index: int, title: str, rows: list[list[str | None]], params: DescriptiveParams
) -> ColumnStats:
    parsed = parse_numeric_column(rows, column_index)
    values = parsed.values
    row_indices = parsed.row_indices
    missing = parsed.missing
    non_numeric = parsed.non_numeric
    n = len(values)
    notes: list[str] = []
    if non_numeric:
        notes.append(f"{non_numeric} non-numeric or non-finite cell(s) were ignored.")

    if n == 0:
        note = "No numeric values"
        return ColumnStats(
            column_index=column_index,
            title=title,
            n=0,
            missing=missing,
            non_numeric=non_numeric,
            frequency=[],
            qq=[],
            shapiro_wilk=_unavailable_normality(note),
            d_agostino_k2=_unavailable_normality(note),
            anderson_darling=AndersonDarlingResult(available=False, note=note),
            kolmogorov_smirnov=_unavailable_normality(note),
            grubbs=GrubbsResult(available=False, alpha=params.alpha, note=note),
            notes=notes,
        )

    arr = np.asarray(values, dtype=float)
    minimum = float(np.min(arr))
    maximum = float(np.max(arr))
    constant = minimum == maximum
    # Work in scaled space so sums, variances, and bins cannot overflow for finite
    # data near the limits of IEEE-754 double precision.
    scale = max(abs(minimum), abs(maximum))
    arr_scaled = arr / scale if scale > 0 else np.zeros_like(arr)
    mean_scaled = float(np.mean(arr_scaled))
    try:
        direct_mean = math.fsum(values) / n
    except OverflowError:
        direct_mean = math.inf
    mean = direct_mean if math.isfinite(direct_mean) else mean_scaled * scale
    # Use the reported mean in scaled space so CV stays invariant under reordering.
    mean_scaled = mean / scale if scale > 0 else 0.0
    q1_scaled, median_scaled, q3_scaled = (
        float(value) for value in np.quantile(arr_scaled, [0.25, 0.5, 0.75], method="linear")
    )
    q1 = q1_scaled * scale
    median = median_scaled * scale
    q3 = q3_scaled * scale

    sd: float | None = None
    sd_scaled: float | None = None
    standardized: np.ndarray | None = None
    if n >= 2:
        if constant:
            sd = 0.0
            sd_scaled = 0.0
        else:
            sd_scaled = float(np.std(arr_scaled, ddof=1))
            if math.isfinite(sd_scaled) and sd_scaled > 0:
                sd_value = sd_scaled * scale
                if math.isfinite(sd_value):
                    sd = sd_value
                else:
                    notes.append("Standard deviation exceeds the representable numeric range.")
                standardized = (arr_scaled - mean_scaled) / sd_scaled
                if not bool(np.all(np.isfinite(standardized))):
                    standardized = None
                    notes.append("Data could not be standardized for further tests.")
            else:
                sd_scaled = None
                notes.append("Standard deviation could not be computed for these data.")

    sem: float | None = None
    if n >= 2:
        if constant:
            sem = 0.0
        elif sd_scaled is not None:
            sem_value = (sd_scaled / math.sqrt(n)) * scale
            if math.isfinite(sem_value):
                sem = sem_value
            else:
                notes.append("Standard error exceeds the representable numeric range.")

    ci_lower: float | None = None
    ci_upper: float | None = None
    if n < 2:
        notes.append("Confidence interval requires at least 2 numeric values.")
    elif constant:
        ci_lower = mean
        ci_upper = mean
    elif sd_scaled is not None:
        t_critical = float(stats.t.ppf(1 - (1 - params.confidence_level) / 2, n - 1))
        if math.isfinite(t_critical):
            half_width = (t_critical * sd_scaled / math.sqrt(n)) * scale
            lower = mean - half_width
            upper = mean + half_width
            if math.isfinite(half_width) and math.isfinite(lower) and math.isfinite(upper):
                ci_lower = lower
                ci_upper = upper
            else:
                notes.append("Confidence interval exceeds the representable numeric range.")
        else:
            notes.append("Confidence interval is not finite at this confidence level.")

    cv_percent: float | None = None
    if n >= 2:
        if mean == 0:
            notes.append("Coefficient of variation is undefined because the mean is zero.")
        elif constant:
            cv_percent = 0.0
        elif sd_scaled is not None and mean_scaled != 0:
            cv_value = 100.0 * sd_scaled / mean_scaled
            if math.isfinite(cv_value):
                cv_percent = cv_value
            else:
                notes.append("Coefficient of variation exceeds the representable numeric range.")
        else:
            notes.append("Coefficient of variation could not be computed for these data.")

    geometric_mean: float | None = None
    if constant and minimum > 0:
        geometric_mean = minimum
    elif all(value > 0 for value in values):
        try:
            geometric_value = math.exp(math.fsum(math.log(value) for value in values) / n)
        except OverflowError:
            notes.append("Geometric mean exceeds the representable numeric range.")
        else:
            if math.isfinite(geometric_value):
                geometric_mean = geometric_value
            else:
                notes.append("Geometric mean exceeds the representable numeric range.")
    else:
        notes.append("Geometric mean requires all values to be positive.")

    skewness: float | None = None
    if n < 3:
        notes.append("Skewness requires at least 3 numeric values.")
    elif constant:
        notes.append("Skewness is undefined for constant data.")
    elif standardized is not None:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            skew_value = float(stats.skew(standardized, bias=False))
        if math.isfinite(skew_value):
            skewness = skew_value
        else:
            notes.append("Skewness could not be computed for these data.")
    else:
        notes.append("Skewness could not be computed for these data.")

    kurtosis: float | None = None
    if n < 4:
        notes.append("Kurtosis requires at least 4 numeric values.")
    elif constant:
        notes.append("Kurtosis is undefined for constant data.")
    elif standardized is not None:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            kurt_value = float(stats.kurtosis(standardized, fisher=True, bias=False))
        if math.isfinite(kurt_value):
            kurtosis = kurt_value
        else:
            notes.append("Kurtosis could not be computed for these data.")
    else:
        notes.append("Kurtosis could not be computed for these data.")

    shapiro_result, dagostino_result, anderson_result, ks_result = _normality_tests(
        values, standardized, constant
    )
    if len(set(values)) < n and n >= 3 and not constant and standardized is not None:
        notes.append("Ties present; Kolmogorov-Smirnov p-value uses the asymptotic method.")
    grubbs_result = _grubbs(values, row_indices, standardized, constant, params.alpha)
    if not grubbs_result.available:
        notes.append(f"Grubbs test unavailable: {grubbs_result.note or 'insufficient data'}.")

    return ColumnStats(
        column_index=column_index,
        title=title,
        n=n,
        missing=missing,
        non_numeric=non_numeric,
        min=minimum,
        q1=q1,
        median=median,
        q3=q3,
        max=maximum,
        mean=mean,
        sd=sd,
        sem=sem,
        ci_lower=ci_lower,
        ci_upper=ci_upper,
        cv_percent=cv_percent,
        skewness=skewness,
        kurtosis=kurtosis,
        geometric_mean=geometric_mean,
        frequency=_frequency(arr_scaled, minimum, maximum, scale, params.frequency_bins),
        qq=_qq_points(values, constant),
        shapiro_wilk=shapiro_result,
        d_agostino_k2=dagostino_result,
        anderson_darling=anderson_result,
        kolmogorov_smirnov=ks_result,
        grubbs=grubbs_result,
        notes=notes,
    )


def _summary_column_stats(
    index: int, title: str, summary: SummaryColumn, params: DescriptiveParams
) -> ColumnStats:
    n = summary.n or 0
    mean = summary.mean
    sd = summary.sd
    sem = summary.sem
    if sem is None and sd is not None and n > 0:
        sem = sd / math.sqrt(n)
    if sd is None and sem is not None and n > 0:
        sd = sem * math.sqrt(n)
    ci_lower = None
    ci_upper = None
    if mean is not None and sem is not None and n >= 2:
        tcrit = float(stats.t.ppf((1 + params.confidence_level) / 2, n - 1))
        margin = tcrit * sem
        ci_lower = mean - margin
        ci_upper = mean + margin
    cv_percent = None
    if mean is not None and mean != 0 and sd is not None:
        cv_percent = 100.0 * sd / abs(mean)
    notes = list(summary.notes)
    if summary.n is None:
        notes = notes or ["Summary statistics are incomplete."]
    normality_note = "Summary data do not include raw values."
    return ColumnStats(
        column_index=index,
        title=title,
        n=n,
        missing=0,
        non_numeric=0,
        min=None,
        q1=None,
        median=None,
        q3=None,
        max=None,
        mean=mean,
        sd=sd,
        sem=sem,
        ci_lower=ci_lower,
        ci_upper=ci_upper,
        cv_percent=cv_percent,
        frequency=[],
        qq=[],
        shapiro_wilk=_unavailable_normality(normality_note),
        d_agostino_k2=_unavailable_normality(normality_note),
        anderson_darling=AndersonDarlingResult(available=False, note=normality_note),
        kolmogorov_smirnov=_unavailable_normality(normality_note),
        grubbs=GrubbsResult(available=False, alpha=params.alpha, note=normality_note),
        notes=notes,
    )


def compute_descriptive(data: DescriptiveInput, params: DescriptiveParams) -> DescriptiveResult:
    """Compute descriptive statistics and normality/outlier checks for each column."""
    if data.kind != "column":
        raise DescriptiveInputError("Descriptive statistics are supported for Column tables.")
    if not data.column_titles:
        raise DescriptiveInputError("The table has no columns.")
    if getattr(data, "entry_mode", "raw") == "summary":
        sd_kind = getattr(data, "summary_sd_kind", None) or "sd"
        summaries = parse_summary_columns(
            data.rows,
            list(range(len(data.column_titles))),
            titles=data.column_titles,
            sd_kind=sd_kind,
        )
        columns = [
            _summary_column_stats(index, title, summary, params)
            for index, (title, summary) in enumerate(
                zip(data.column_titles, summaries, strict=True)
            )
        ]
    else:
        columns = [
            _analyze_column(index, title, data.rows, params)
            for index, title in enumerate(data.column_titles)
        ]
    checks = build_checks(params, columns)
    summary = summarize_descriptive(params, columns)
    return DescriptiveResult(
        table_id=data.table_id,
        table_name=data.table_name,
        kind=data.kind,
        params=params,
        columns=columns,
        checks=checks,
        summary=summary,
    )
