"""Plain-language summaries for Fisher LSD post-hoc comparisons."""

from __future__ import annotations

from app.stats.fisher_lsd_models import FisherLSDComparison, FisherLSDResult


def _fmt(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.6g}"


def _comparison_sentence(comparison: FisherLSDComparison, result: FisherLSDResult) -> str:
    confidence_percent = result.params.confidence_level * 100.0
    return (
        f'"{comparison.group_a_title}" minus "{comparison.group_b_title}": '
        f"mean difference = {_fmt(comparison.mean_difference)}, "
        f"SE = {_fmt(comparison.standard_error)}, "
        f"df = {_fmt(comparison.df)}, "
        f"t = {_fmt(comparison.t_statistic)}, "
        f"p = {_fmt(comparison.p_value)}, "
        f"{confidence_percent:g}% CI [{_fmt(comparison.ci_lower)}, "
        f"{_fmt(comparison.ci_upper)}], alpha = {result.params.alpha:g}, "
        f"rejected = {'yes' if comparison.rejected else 'no'}."
    )


def _most_significant(result: FisherLSDResult) -> FisherLSDComparison | None:
    available = [
        comparison
        for comparison in result.comparisons
        if comparison.available and comparison.p_value is not None
    ]
    if not available:
        return None
    return min(available, key=lambda comparison: comparison.p_value or 0.0)


def summarize_fisher_lsd(result: FisherLSDResult) -> str:
    group_parts = [
        f'"{group.title}" (n = {group.n}, mean = {_fmt(group.mean)}, '
        f"variance = {_fmt(group.variance)}, SD = {_fmt(group.sd)})"
        for group in result.group_summaries
    ]
    sentences = [
        "Fisher LSD compared "
        + str(len(result.groups))
        + " groups using the pooled within-group variance: "
        + "; ".join(group_parts)
        + "."
    ]
    available = [comparison for comparison in result.comparisons if comparison.available]
    unavailable = [comparison for comparison in result.comparisons if not comparison.available]
    if not available:
        reasons: list[str] = []
        for comparison in unavailable:
            if comparison.note and comparison.note not in reasons:
                reasons.append(comparison.note)
        sentences.append(
            "Fisher LSD could not compute any pairwise comparisons: "
            f"{'; '.join(reasons) or 'insufficient data'}."
        )
    else:
        confidence_percent = result.params.confidence_level * 100.0
        rejected = [comparison for comparison in available if comparison.rejected]
        sentences.append(
            f"{len(available)} pairwise comparison(s) were computed with the pooled "
            "within-group variance and unadjusted p-values; "
            f"{len(rejected)} rejected the null of equal means at alpha = "
            f"{result.params.alpha:g}. Confidence intervals are {confidence_percent:g}% "
            "and are unadjusted for multiple comparisons."
        )
        most_significant = _most_significant(result)
        if most_significant is not None:
            sentences.append(
                "Smallest Fisher LSD p-value: " + _comparison_sentence(most_significant, result)
            )
        if unavailable:
            sentences.append(
                f"{len(unavailable)} comparison(s) were unavailable: "
                + "; ".join(
                    f'"{comparison.group_a_title}" vs "{comparison.group_b_title}"'
                    for comparison in unavailable
                )
                + "."
            )
    if result.homogeneity.available and result.homogeneity.p_value is not None:
        if result.homogeneity.p_value < result.params.alpha:
            sentences.append(
                "Bartlett's test rejected equal variances at alpha = "
                f"{result.params.alpha:g} (p = {_fmt(result.homogeneity.p_value)}); "
                "Fisher LSD assumes equal variances."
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
