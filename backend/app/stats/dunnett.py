"""Dunnett post-hoc comparisons of treatment groups against a control group.

Column tables treat every column as one group. Grouped tables reuse the
replicate-pooling rules in :mod:`app.stats.grouping`. Comparisons use the
pooled within-group mean square from an ordinary one-way ANOVA (equal-variance
assumption), the Dunnett single-step two-sided p-values and simultaneous
confidence intervals, and an explicit family-wise coverage level. Values are
divided by a power of two before computation so extreme finite data stays
finite; scale-dependent outputs are multiplied back afterwards.

Dunnett probabilities are evaluated with deterministic quadrature over the
shared control-group normal variate and the pooled chi-square variance, rather
than SciPy's randomized ``dunnett`` integration. With one treatment group the
distribution reduces to Student's t.
"""

from __future__ import annotations

import math
from functools import lru_cache

import numpy as np
from numpy.polynomial.hermite import hermgauss
from scipy import optimize, stats
from scipy.linalg import eigh_tridiagonal
from scipy.special import ndtr

from app.stats.common import bartlett_homogeneity
from app.stats.dunnett_checks import build_checks
from app.stats.dunnett_models import (
    DunnettAnova,
    DunnettColumn,
    DunnettComparison,
    DunnettGroupOption,
    DunnettGroupSummary,
    DunnettInput,
    DunnettInputError,
    DunnettParams,
    DunnettResult,
)
from app.stats.dunnett_summary import summarize_dunnett
from app.stats.posthoc import (
    build_group_summaries,
    finite_or_none,
    hedges_g_effect,
    parse_groups,
    resolve_groups,
    scale_groups,
)

__all__ = [
    "DunnettColumn",
    "DunnettInput",
    "DunnettInputError",
    "DunnettParams",
    "DunnettResult",
    "compute_dunnett",
]

_QUADRATURE_NODES = 160
_MISSING_SIZE_NOTE = "Every group requires at least 2 numeric values"
_ZERO_VARIANCE_NOTE = "Within-group variance is zero; Dunnett's test is undefined"
_CRITICAL_NOTE = "Dunnett critical value is not computable for these data"


def _unavailable_comparison(
    comparison_index: int,
    group: DunnettGroupOption,
    control: DunnettGroupOption,
    note: str,
) -> DunnettComparison:
    return DunnettComparison(
        comparison_index=comparison_index,
        group_index=group.group_index,
        group_title=group.title,
        control_group_index=control.group_index,
        control_group_title=control.title,
        available=False,
        note=note,
    )


@lru_cache(maxsize=64)
def _quadrature_nodes(df: int) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Return normalized Gauss-Hermite and generalized Gauss-Laguerre nodes."""
    x_hermite, w_hermite = hermgauss(_QUADRATURE_NODES)
    z_nodes = np.sqrt(2.0) * x_hermite
    z_weights = w_hermite / math.sqrt(math.pi)
    # Golub-Welsch for generalized Laguerre with normalized weights. SciPy's
    # roots_genlaguerre scales weights by Gamma(df / 2), which overflows for
    # df above about 340; the eigenvectors give the normalized weights directly.
    alpha = df / 2.0 - 1.0
    index = np.arange(_QUADRATURE_NODES, dtype=float)
    diagonal = 2.0 * index + alpha + 1.0
    off_diagonal = np.sqrt(
        np.arange(1.0, _QUADRATURE_NODES) * (np.arange(1.0, _QUADRATURE_NODES) + alpha)
    )
    try:
        x_weights, eigenvectors = eigh_tridiagonal(diagonal, off_diagonal)
    except (np.linalg.LinAlgError, ValueError) as exc:
        raise ValueError("Dunnett quadrature is not computable.") from exc
    if not (np.all(np.isfinite(x_weights)) and np.all(np.isfinite(eigenvectors))):
        raise ValueError("Dunnett quadrature is not computable.")
    w_weights = np.square(eigenvectors[0, :])
    return z_nodes, z_weights, 2.0 * x_weights, w_weights


def _dunnett_tail(
    critical: float,
    treatment_sizes: list[int],
    control_size: int,
    df: int,
) -> float:
    """Return P(max_j |T_j| >= critical) for the two-sided Dunnett contrasts."""
    if len(treatment_sizes) == 1:
        return min(1.0, max(0.0, float(2.0 * stats.t.sf(critical, df))))
    if critical <= 0.0:
        return 1.0
    z_nodes, z_weights, chi_nodes, chi_weights = _quadrature_nodes(df)
    radius = critical * np.sqrt(chi_nodes / df)
    sizes = np.asarray(treatment_sizes, dtype=float)
    a = np.sqrt(control_size / (sizes + control_size))[:, None, None]
    b = np.sqrt(sizes / (sizes + control_size))[:, None, None]
    z = z_nodes[None, None, :]
    r = radius[None, :, None]
    upper = (b * z + r) / a
    lower = (b * z - r) / a
    per_group = np.clip(ndtr(-upper) + ndtr(lower), 0.0, 1.0)
    any_group = 1.0 - np.prod(1.0 - per_group, axis=0)
    tail = float(chi_weights @ (any_group @ z_weights))
    return min(1.0, max(0.0, tail))


def _dunnett_critical(
    confidence_level: float,
    treatment_sizes: list[int],
    control_size: int,
    df: int,
) -> float | None:
    """Return the two-sided Dunnett critical value for family-wise coverage."""
    target_tail = 1.0 - confidence_level
    if len(treatment_sizes) == 1:
        value = float(stats.t.isf(target_tail / 2.0, df))
    else:

        def objective(candidate: float) -> float:
            return _dunnett_tail(candidate, treatment_sizes, control_size, df) - target_tail

        upper = 1.0
        try:
            while objective(upper) > 0.0 and upper < 1e6:
                upper *= 2.0
            if objective(upper) > 0.0:
                return None
            value = float(optimize.brentq(objective, 0.0, upper, xtol=1e-13, rtol=1e-13))
        except (ValueError, FloatingPointError, np.linalg.LinAlgError):
            return None
    return value if math.isfinite(value) and value > 0.0 else None


def compute_dunnett(data: DunnettInput, params: DunnettParams) -> DunnettResult:
    """Run Dunnett comparisons against the chosen control group."""
    groups = resolve_groups(
        data.kind, data.columns, DunnettGroupOption, "Dunnett", DunnettInputError
    )
    if len(groups) < 2:
        raise DunnettInputError("At least two groups are required for Dunnett comparisons.")
    control_index = params.control_group_index
    if control_index >= len(groups):
        raise DunnettInputError(
            f"Control group index {control_index} is out of range for {len(groups)} groups."
        )
    parsed = parse_groups(data.rows, groups)
    scaled_values, scale = scale_groups(parsed)
    summaries = build_group_summaries(DunnettGroupSummary, groups, parsed, scaled_values, scale)
    homogeneity = bartlett_homogeneity(scaled_values)

    k = len(groups)
    sizes = [int(values.size) for values in scaled_values]
    total_n = sum(sizes)
    df = total_n - k
    control = groups[control_index]
    treatment_indices = [index for index in range(k) if index != control_index]
    treatment_sizes = [sizes[index] for index in treatment_indices]
    control_size = sizes[control_index]

    note: str | None = None
    mse: float | None = None
    d_critical: float | None = None
    means: list[float] = []
    variances: list[float] = []
    if any(size < 2 for size in sizes):
        note = _MISSING_SIZE_NOTE
    else:
        means = [float(np.mean(values)) for values in scaled_values]
        variances = [float(np.var(values, ddof=1)) for values in scaled_values]
        ss_within = sum(
            float(np.sum((values - mean) ** 2))
            for values, mean in zip(scaled_values, means, strict=True)
        )
        mse = ss_within / df
        if not math.isfinite(mse) or mse <= 0.0:
            note = _ZERO_VARIANCE_NOTE
        else:
            d_critical = _dunnett_critical(
                params.confidence_level, treatment_sizes, control_size, df
            )
            if d_critical is None:
                note = _CRITICAL_NOTE
        if note is not None:
            mse = None
            d_critical = None

    comparisons: list[DunnettComparison] = []
    for comparison_index, group_index in enumerate(treatment_indices):
        group = groups[group_index]
        if note is not None:
            comparisons.append(_unavailable_comparison(comparison_index, group, control, note))
            continue
        assert mse is not None and d_critical is not None
        mean_difference = means[group_index] - means[control_index]
        standard_error = math.sqrt(mse * (1.0 / sizes[group_index] + 1.0 / control_size))
        t_statistic = mean_difference / standard_error
        try:
            p_value = _dunnett_tail(abs(t_statistic), treatment_sizes, control_size, df)
        except (ValueError, FloatingPointError, np.linalg.LinAlgError):
            p_value = None
            note = _CRITICAL_NOTE
        half_width = d_critical * standard_error
        g, g_lower, g_upper = hedges_g_effect(
            mean_difference,
            sizes[group_index],
            sizes[control_index],
            variances[group_index],
            variances[control_index],
            params.confidence_level,
        )
        comparisons.append(
            DunnettComparison(
                comparison_index=comparison_index,
                group_index=group.group_index,
                group_title=group.title,
                control_group_index=control.group_index,
                control_group_title=control.title,
                available=True,
                mean_difference=finite_or_none(mean_difference * scale),
                standard_error=finite_or_none(standard_error * scale),
                t_statistic=finite_or_none(t_statistic),
                p_value=finite_or_none(p_value),
                rejected=p_value is not None and p_value <= params.alpha,
                ci_lower=finite_or_none((mean_difference - half_width) * scale),
                ci_upper=finite_or_none((mean_difference + half_width) * scale),
                effect_size=g,
                effect_size_ci_lower=g_lower,
                effect_size_ci_upper=g_upper,
            )
        )
    anova = DunnettAnova(
        available=note is None,
        mse=finite_or_none(mse * scale * scale) if mse is not None else None,
        df=df if note is None else None,
        d_critical=finite_or_none(d_critical),
        total_n=total_n,
        num_groups=k,
        note=note,
    )
    result = DunnettResult(
        table_id=data.table_id,
        table_name=data.table_name,
        kind=data.kind,
        params=params,
        groups=groups,
        group_summaries=summaries,
        anova=anova,
        homogeneity=homogeneity,
        comparisons=comparisons,
        checks=[],
        summary="",
    )
    result.checks = build_checks(result)
    result.summary = summarize_dunnett(result)
    return result
