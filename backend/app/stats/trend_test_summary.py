"""Plain-language summaries for the post-test for trend."""

from __future__ import annotations

from app.stats.trend_test_models import TrendTestResult


def _fmt(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.6g}"


def summarize_trend_test(result: TrendTestResult) -> str:
    group_parts = [
        f'"{group.title}" (n = {group.n}, mean = {_fmt(group.mean)}, SD = {_fmt(group.sd)})'
        for group in result.group_summaries
    ]
    sentences = [
        f"The trend test compared {len(result.groups)} ordered groups after ordinary "
        "one-way ANOVA: " + "; ".join(group_parts) + "."
    ]
    anova = result.anova
    if not anova.available:
        sentences.append(
            f"The trend test could not be computed: {anova.note or 'insufficient data'}."
        )
    else:
        confidence_percent = result.params.confidence_level * 100.0
        sentences.append(
            f"Pooled within-group mean square MSE = {_fmt(anova.mse)} with "
            f"df = {anova.df} (N = {anova.total_n})."
        )
        trend = result.trend
        if trend.available:
            rejected = "yes" if trend.rejected else "no"
            sentences.append(
                f"Linear trend slope = {_fmt(trend.slope)} per group step, "
                f"SE = {_fmt(trend.standard_error)}, t = {_fmt(trend.t_statistic)}, "
                f"df = {_fmt(trend.df)}, p = {_fmt(trend.p_value)}, "
                f"{confidence_percent:g}% CI [{_fmt(trend.ci_lower)}, "
                f"{_fmt(trend.ci_upper)}], R squared = {_fmt(trend.r_squared)}, "
                f"alpha = {result.params.alpha:g}, rejected = {rejected}."
            )
        linearity = result.linearity
        if linearity.available:
            rejected = "yes" if linearity.rejected else "no"
            sentences.append(
                f"Deviation from linearity: F = {_fmt(linearity.f_statistic)}, "
                f"df = ({_fmt(linearity.df)}, {_fmt(anova.df)}), "
                f"p = {_fmt(linearity.p_value)}, alpha = {result.params.alpha:g}, "
                f"rejected = {rejected}."
            )
        else:
            sentences.append(
                f"Deviation from linearity was not computed: "
                f"{linearity.note or 'insufficient groups'}."
            )
    if result.homogeneity.available and result.homogeneity.p_value is not None:
        if result.homogeneity.p_value < result.params.alpha:
            sentences.append(
                "Bartlett's test rejected equal variances at alpha = "
                f"{result.params.alpha:g} (p = {_fmt(result.homogeneity.p_value)}); "
                "the trend test assumes equal variances, so interpret it with caution."
            )
        else:
            sentences.append(
                "Bartlett's test did not reject equal variances at alpha = "
                f"{result.params.alpha:g} (p = {_fmt(result.homogeneity.p_value)})."
            )
    rejected_normality = [
        group.title
        for group in result.group_summaries
        if group.normality.available
        and group.normality.p_value is not None
        and group.normality.p_value < result.params.alpha
    ]
    if rejected_normality:
        sentences.append(
            "Note: Shapiro-Wilk rejected normality at alpha = "
            f"{result.params.alpha:g} for: "
            + ", ".join(f'"{title}"' for title in rejected_normality)
            + "."
        )
    non_numeric = [group.title for group in result.group_summaries if group.non_numeric > 0]
    if non_numeric:
        sentences.append(
            "Non-numeric or non-finite cells were ignored for: "
            + ", ".join(f'"{title}"' for title in non_numeric)
            + "."
        )
    return " ".join(sentences)
