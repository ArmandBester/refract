"""Plain-language summaries for multiple t tests."""

from __future__ import annotations

from app.stats.multiple_t_models import MultipleTComparison, MultipleTResult

_ADJUSTMENT_LABELS = {
    "benjamini_hochberg": "Benjamini-Hochberg",
    "benjamini_krieger_yekutieli": "Benjamini-Krieger-Yekutieli",
    "bonferroni": "Bonferroni",
}


def _fmt(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.6g}"


def _test_label(test: str) -> str:
    return "Student two-sample t test" if test == "student_t" else "Welch two-sample t test"


def _comparison_sentence(comparison: MultipleTComparison, alpha: float) -> str:
    if not comparison.available:
        return (
            f'"{comparison.group_a_title}" vs "{comparison.group_b_title}" was unavailable: '
            f"{comparison.note or 'insufficient data'}."
        )
    return (
        f'"{comparison.group_a_title}" minus "{comparison.group_b_title}": '
        f"mean difference = {_fmt(comparison.estimate)}, "
        f"t = {_fmt(comparison.statistic)}, df = {_fmt(comparison.df)}, "
        f"raw p = {_fmt(comparison.p_value)}, "
        f"adjusted p = {_fmt(comparison.adjusted_p_value)}, "
        f"alpha = {alpha:g}, rejected = "
        f"{'yes' if comparison.rejected else 'no'}."
    )


def _most_significant(result: MultipleTResult) -> MultipleTComparison | None:
    available = [
        comparison
        for comparison in result.comparisons
        if comparison.available and comparison.p_value is not None
    ]
    if not available:
        return None
    return min(
        available,
        key=lambda comparison: (
            comparison.adjusted_p_value
            if comparison.adjusted_p_value is not None
            else comparison.p_value
            if comparison.p_value is not None
            else 1.0,
            comparison.p_value if comparison.p_value is not None else 1.0,
        ),
    )


def summarize_multiple_t(result: MultipleTResult) -> str:
    group_parts = [
        f'"{group.title}" (n = {group.n}, mean = {_fmt(group.mean)}, SD = {_fmt(group.sd)})'
        for group in result.group_summaries
    ]
    sentences = [
        f"{_test_label(result.params.test)} compared {len(result.groups)} groups: "
        + "; ".join(group_parts)
        + "."
    ]
    if result.params.comparison_mode == "all_pairs":
        mode = "all pairwise comparisons"
    else:
        control_title = result.groups[result.params.control_group].title
        mode = f'comparisons against control group "{control_title}"'

    adjustment = result.adjustment
    sentences.append(
        f"{adjustment.total_comparisons} comparison(s) were requested ({mode}); "
        f"{adjustment.family_size} comparison(s) were defined and entered the "
        f"{_ADJUSTMENT_LABELS[adjustment.method]} adjustment family."
    )
    if adjustment.total_comparisons != adjustment.family_size:
        excluded = adjustment.total_comparisons - adjustment.family_size
        sentences.append(
            f"{excluded} unavailable comparison(s) were excluded from the adjustment family."
        )
    sentences.append(
        f"At alpha = {result.params.alpha:g}, {adjustment.raw_rejections} comparison(s) "
        f"had raw p <= alpha and {adjustment.adjusted_rejections} remained rejected after "
        f"{_ADJUSTMENT_LABELS[adjustment.method]} adjustment. Confidence intervals are "
        "reported at the requested level and are unadjusted for multiple comparisons."
    )
    most_significant = _most_significant(result)
    if most_significant is not None:
        sentences.append(
            "Smallest adjusted p-value: "
            + _comparison_sentence(most_significant, result.params.alpha)
        )
    else:
        sentences.append("No comparison could be computed.")
    unavailable = [
        comparison
        for comparison in result.comparisons
        if not comparison.available and comparison.note
    ]
    notes = []
    for comparison in unavailable:
        note = comparison.note
        if note and note not in notes:
            notes.append(note)
    if notes:
        sentences.append("Unavailable comparison notes: " + " ".join(notes))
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
    return " ".join(sentences)
