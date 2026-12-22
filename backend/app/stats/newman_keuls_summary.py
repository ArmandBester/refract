"""Plain-language summaries for Newman-Keuls post-hoc comparisons."""

from __future__ import annotations

from app.stats.newman_keuls_models import NewmanKeulsComparison, NewmanKeulsResult


def _fmt(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.6g}"


def _comparison_sentence(comparison: NewmanKeulsComparison, result: NewmanKeulsResult) -> str:
    confidence_percent = result.params.confidence_level * 100.0
    return (
        f'"{comparison.group_a_title}" minus "{comparison.group_b_title}": '
        f"mean difference = {_fmt(comparison.mean_difference)}, "
        f"SE = {_fmt(comparison.standard_error)}, "
        f"q = {_fmt(comparison.q_statistic)}, "
        f"p = {_fmt(comparison.p_value)}, "
        f"{confidence_percent:g}% CI [{_fmt(comparison.ci_lower)}, "
        f"{_fmt(comparison.ci_upper)}], alpha = {result.params.alpha:g}, "
        f"rejected = {'yes' if comparison.rejected else 'no'}."
    )


def _most_significant(result: NewmanKeulsResult) -> NewmanKeulsComparison | None:
    available = [
        comparison
        for comparison in result.comparisons
        if comparison.available and comparison.p_value is not None
    ]
    if not available:
        return None
    return min(available, key=lambda comparison: comparison.p_value or 0.0)


def summarize_newman_keuls(result: NewmanKeulsResult) -> str:
    group_parts = [
        f'"{group.title}" (n = {group.n}, mean = {_fmt(group.mean)}, SD = {_fmt(group.sd)})'
        for group in result.group_summaries
    ]
    sentences = [
        f"Newman-Keuls compared {len(result.groups)} groups after ordinary one-way ANOVA: "
        + "; ".join(group_parts)
        + "."
    ]
    anova = result.anova
    if not anova.available:
        sentences.append(
            f"Newman-Keuls could not be computed: {anova.note or 'insufficient data'}."
        )
    else:
        confidence_percent = result.params.confidence_level * 100.0
        sentences.append(
            f"Pooled within-group mean square MSE = {_fmt(anova.mse)} with "
            f"df = {anova.df} (N = {anova.total_n}). The studentized range critical "
            f"value for {confidence_percent:g}% simultaneous confidence intervals was "
            f"q = {_fmt(anova.q_critical)}."
        )
        available = [comparison for comparison in result.comparisons if comparison.available]
        rejected = [comparison for comparison in available if comparison.rejected]
        sentences.append(
            f"{len(result.comparisons)} pairwise comparison(s) were computed; "
            f"{len(rejected)} rejected the null of equal means at alpha = "
            f"{result.params.alpha:g}."
        )
        most_significant = _most_significant(result)
        if most_significant is not None:
            sentences.append(
                "Smallest Newman-Keuls p-value: " + _comparison_sentence(most_significant, result)
            )
    if result.homogeneity.available and result.homogeneity.p_value is not None:
        if result.homogeneity.p_value < result.params.alpha:
            sentences.append(
                "Bartlett's test rejected equal variances at alpha = "
                f"{result.params.alpha:g} (p = {_fmt(result.homogeneity.p_value)}); "
                "Newman-Keuls assumes equal variances, so interpret it with caution."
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
