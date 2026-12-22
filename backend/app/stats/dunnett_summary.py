"""Plain-language summaries for Dunnett post-hoc comparisons."""

from __future__ import annotations

from app.stats.dunnett_models import DunnettComparison, DunnettResult


def _fmt(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.6g}"


def _comparison_sentence(comparison: DunnettComparison, result: DunnettResult) -> str:
    confidence_percent = result.params.confidence_level * 100.0
    return (
        f'"{comparison.group_title}" minus "{comparison.control_group_title}": '
        f"mean difference = {_fmt(comparison.mean_difference)}, "
        f"SE = {_fmt(comparison.standard_error)}, "
        f"t = {_fmt(comparison.t_statistic)}, "
        f"p = {_fmt(comparison.p_value)}, "
        f"{confidence_percent:g}% CI [{_fmt(comparison.ci_lower)}, "
        f"{_fmt(comparison.ci_upper)}], alpha = {result.params.alpha:g}, "
        f"rejected = {'yes' if comparison.rejected else 'no'}."
    )


def _most_significant(result: DunnettResult) -> DunnettComparison | None:
    available = [
        comparison
        for comparison in result.comparisons
        if comparison.available and comparison.p_value is not None
    ]
    if not available:
        return None
    return min(available, key=lambda comparison: comparison.p_value or 0.0)


def summarize_dunnett(result: DunnettResult) -> str:
    control_title = result.groups[result.params.control_group_index].title
    group_parts = [
        f'"{group.title}" (n = {group.n}, mean = {_fmt(group.mean)}, SD = {_fmt(group.sd)})'
        for group in result.group_summaries
    ]
    sentences = [
        f"Dunnett's test compared {len(result.comparisons)} treatment group(s) against "
        f'control group "{control_title}" with pooled one-way ANOVA variance: '
        + "; ".join(group_parts)
        + "."
    ]
    anova = result.anova
    if not anova.available:
        sentences.append(
            f"Dunnett's test could not be computed: {anova.note or 'insufficient data'}."
        )
    else:
        confidence_percent = result.params.confidence_level * 100.0
        sentences.append(
            f"Pooled within-group mean square MSE = {_fmt(anova.mse)} with "
            f"df = {anova.df} (N = {anova.total_n}). The two-sided Dunnett critical "
            f"value for {confidence_percent:g}% simultaneous confidence intervals was "
            f"d = {_fmt(anova.d_critical)}."
        )
        available = [comparison for comparison in result.comparisons if comparison.available]
        rejected = [comparison for comparison in available if comparison.rejected]
        sentences.append(
            f"{len(available)} comparison(s) were computed; {len(rejected)} rejected "
            f"the null of equal means at alpha = {result.params.alpha:g}."
        )
        most_significant = _most_significant(result)
        if most_significant is not None:
            sentences.append(
                "Smallest Dunnett p-value: " + _comparison_sentence(most_significant, result)
            )
    if result.homogeneity.available and result.homogeneity.p_value is not None:
        if result.homogeneity.p_value < result.params.alpha:
            sentences.append(
                "Bartlett's test rejected equal variances at alpha = "
                f"{result.params.alpha:g} (p = {_fmt(result.homogeneity.p_value)}); "
                "Dunnett's test assumes equal variances, so interpret it with caution."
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
