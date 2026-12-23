"""Plain-language summaries for repeated-measures pairwise post-hoc tests."""

from __future__ import annotations

from app.stats.repeated_measures_posthoc_models import RepeatedMeasuresPosthocResult


def _fmt(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.6g}"


def summarize_repeated_measures_posthoc(result: RepeatedMeasuresPosthocResult) -> str:
    params = result.params
    group_parts = [
        f'"{group.title}" (n = {group.n}, mean = {_fmt(group.mean)}, SD = {_fmt(group.sd)})'
        for group in result.group_summaries
    ]
    sentences = [
        "Repeated-measures post-hoc paired t tests compared "
        f"{len(result.groups)} conditions across {len(result.group_summaries)} condition "
        "summaries: " + "; ".join(group_parts) + "."
    ]
    available = [comparison for comparison in result.comparisons if comparison.available]
    raw_rejections = sum(1 for comparison in available if comparison.raw_rejected is True)
    adjusted_rejections = sum(1 for comparison in available if comparison.rejected is True)
    sentences.append(
        f"Compared {len(result.comparisons)} pair(s) with {params.adjustment} "
        f"adjustment: {raw_rejections} raw and {adjusted_rejections} adjusted "
        f"rejection(s) at alpha = {params.alpha:g}."
    )
    if available:
        best = min(
            available,
            key=lambda comparison: (
                comparison.p_adjusted if comparison.p_adjusted is not None else 1.0
            ),
        )
        if best.p_adjusted is not None:
            sentences.append(
                f'Smallest adjusted p-value: "{best.group_a_title}" vs '
                f'"{best.group_b_title}", p = {_fmt(best.p_adjusted)}.'
            )
    unavailable = [comparison for comparison in result.comparisons if not comparison.available]
    if unavailable:
        notes = sorted({comparison.note for comparison in unavailable if comparison.note})
        sentences.append(
            f"{len(unavailable)} comparison(s) were unavailable: " + "; ".join(notes) + "."
        )
    normality_warnings = [
        group.title
        for group in result.group_summaries
        if group.normality.available
        and group.normality.p_value is not None
        and group.normality.p_value < params.alpha
    ]
    if normality_warnings:
        sentences.append(
            "Shapiro-Wilk rejected normality at alpha = "
            f"{params.alpha:g} for: "
            + ", ".join(f'"{title}"' for title in normality_warnings)
            + "."
        )
    sentences.append(
        "Confidence intervals are per-comparison intervals at "
        f"confidence level {params.confidence_level:g} and are not adjusted for "
        "multiplicity."
    )
    return " ".join(sentences)
