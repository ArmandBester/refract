"""Plain-language summaries for the Kruskal-Wallis omnibus test."""

from __future__ import annotations

from app.stats.kruskal_wallis_models import KruskalWallisResult


def _fmt(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.6g}"


def summarize_kruskal_wallis(result: KruskalWallisResult) -> str:
    group_parts = [
        (
            f'"{group.title}" (n = {group.n}, median = {_fmt(group.median)}, '
            f"IQR = {_fmt(group.iqr)}, mean rank = {_fmt(group.mean_rank)})"
        )
        for group in result.group_summaries
    ]
    sentences = [
        f"Kruskal-Wallis test compared {len(result.groups)} groups: " + "; ".join(group_parts) + "."
    ]
    omnibus = result.omnibus
    if not omnibus.available:
        sentences.append(
            f"The Kruskal-Wallis test could not be computed: {omnibus.note or 'insufficient data'}."
        )
    else:
        assert omnibus.p_value is not None
        rejected = omnibus.p_value <= result.params.alpha
        decision = (
            "reject the null hypothesis of equal distributions"
            if rejected
            else "do not reject the null hypothesis of equal distributions"
        )
        sentences.append(
            f"H({omnibus.df}) = {_fmt(omnibus.statistic)}, "
            f"p = {_fmt(omnibus.p_value)}, alpha = {result.params.alpha:g}: "
            f"{decision}."
        )
        tie_clause = (
            f" A tie correction of {_fmt(omnibus.tie_correction)} was applied."
            if omnibus.ties_present and omnibus.tie_correction is not None
            else " No ties were present, so the tie correction is 1."
        )
        sentences.append(
            "Effect size: rank epsilon squared = "
            f"{_fmt(omnibus.epsilon_squared)}, computed as H / (N - 1) and "
            f"clamped to [0, 1].{tie_clause}"
        )
    non_numeric = [group.title for group in result.group_summaries if group.non_numeric > 0]
    if non_numeric:
        sentences.append(
            "Non-numeric or non-finite cells were ignored for: "
            + ", ".join(f'"{title}"' for title in non_numeric)
            + "."
        )
    return " ".join(sentences)
