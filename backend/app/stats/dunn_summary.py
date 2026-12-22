"""Plain-language summaries for Dunn post-hoc comparisons."""

from __future__ import annotations

from app.stats.dunn_models import DunnPosthocComparison, DunnPosthocResult
from app.stats.p_adjust import ADJUSTMENT_LABELS


def _fmt(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.6g}"


def _comparison_sentence(comparison: DunnPosthocComparison, alpha: float) -> str:
    return (
        f'"{comparison.group_a_title}" minus "{comparison.group_b_title}": '
        f"mean rank difference = {_fmt(comparison.mean_rank_difference)}, "
        f"z = {_fmt(comparison.z_value)}, "
        f"raw p = {_fmt(comparison.p_value)}, "
        f"adjusted p = {_fmt(comparison.adjusted_p_value)}, "
        f"alpha = {alpha:g}, rejected = "
        f"{'yes' if comparison.rejected else 'no'}."
    )


def _most_significant(result: DunnPosthocResult) -> DunnPosthocComparison | None:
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
            comparison.adjusted_p_value if comparison.adjusted_p_value is not None else 1.0
        ),
    )


def summarize_dunn_posthoc(result: DunnPosthocResult) -> str:
    group_parts = [
        (
            f'"{group.title}" (n = {group.n}, median = {_fmt(group.median)}, '
            f"mean rank = {_fmt(group.mean_rank)})"
        )
        for group in result.group_summaries
    ]
    sentences = [
        f"Dunn post-hoc comparisons compared {len(result.groups)} groups: "
        + "; ".join(group_parts)
        + "."
    ]
    tie_clause = (
        f" Ties were present and the tie correction factor was {_fmt(result.tie_correction)}."
        if result.ties_present and result.tie_correction is not None
        else " No ties were present."
    )
    sentences.append(f"Pooled ranks used total N = {result.total_n} observations." + tie_clause)
    adjustment = result.adjustment
    sentences.append(
        f"{adjustment.total_comparisons} pairwise comparison(s) were requested; "
        f"{adjustment.family_size} comparison(s) were defined and entered the "
        f"{ADJUSTMENT_LABELS[adjustment.method]} adjustment family."
    )
    if adjustment.total_comparisons != adjustment.family_size:
        excluded = adjustment.total_comparisons - adjustment.family_size
        sentences.append(
            f"{excluded} unavailable comparison(s) were excluded from the adjustment family."
        )
    sentences.append(
        f"At alpha = {result.params.alpha:g}, {adjustment.raw_rejections} comparison(s) "
        f"had raw p <= alpha and {adjustment.adjusted_rejections} remained rejected after "
        f"{ADJUSTMENT_LABELS[adjustment.method]} adjustment."
    )
    most_significant = _most_significant(result)
    if most_significant is not None:
        sentences.append(
            "Smallest adjusted p-value: "
            + _comparison_sentence(most_significant, result.params.alpha)
        )
    else:
        sentences.append("No Dunn comparison could be computed.")
    unavailable = [
        comparison
        for comparison in result.comparisons
        if not comparison.available and comparison.note
    ]
    notes: list[str] = []
    for comparison in unavailable:
        note = comparison.note
        if note and note not in notes:
            notes.append(note)
    if notes:
        sentences.append("Unavailable comparison notes: " + " ".join(notes))
    non_numeric = [group.title for group in result.group_summaries if group.non_numeric > 0]
    if non_numeric:
        sentences.append(
            "Non-numeric or non-finite cells were ignored for: "
            + ", ".join(f'"{title}"' for title in non_numeric)
            + "."
        )
    return " ".join(sentences)
