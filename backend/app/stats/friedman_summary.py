"""Plain-language summaries for Friedman's repeated-measures test."""

from __future__ import annotations

from app.stats.friedman_models import FriedmanResult


def _fmt(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.6g}"


def summarize_friedman(result: FriedmanResult) -> str:
    group_parts = [
        (
            f'"{group.title}" (n = {group.n}, median = {_fmt(group.median)}, '
            f"IQR = {_fmt(group.iqr)}, mean rank = {_fmt(group.mean_rank)})"
        )
        for group in result.group_summaries
    ]
    sentences = [
        f"Friedman test compared {len(result.groups)} treatments across "
        f"{result.blocks.blocks_used} complete block(s): " + "; ".join(group_parts) + "."
    ]
    omnibus = result.omnibus
    if not omnibus.available:
        sentences.append(
            f"The Friedman test could not be computed: {omnibus.note or 'insufficient data'}."
        )
    else:
        assert omnibus.p_value is not None
        rejected = omnibus.p_value <= result.params.alpha
        decision = (
            "reject the null hypothesis of no treatment effect within blocks"
            if rejected
            else "do not reject the null hypothesis of no treatment effect within blocks"
        )
        sentences.append(
            f"chi-squared({omnibus.df}) = {_fmt(omnibus.statistic)}, "
            f"p = {_fmt(omnibus.p_value)}, alpha = {result.params.alpha:g}: "
            f"{decision}."
        )
        tie_clause = (
            f" A tie correction of {_fmt(omnibus.tie_correction)} was applied."
            if omnibus.ties_present and omnibus.tie_correction is not None
            else " No ties were present within blocks, so the tie correction is 1."
        )
        sentences.append(
            "Effect size: Kendall's W = "
            f"{_fmt(omnibus.kendall_w)}, computed as chi-squared / "
            f"(n_blocks * (k - 1)) and clamped to [0, 1].{tie_clause}"
        )
    if omnibus.num_groups == 2:
        sentences.append(
            "With two groups, Friedman's test is equivalent to a sign test on the "
            "paired differences."
        )
    blocks = result.blocks
    if blocks.excluded_rows > 0:
        sentences.append(
            f"{blocks.excluded_rows} of {blocks.total_rows} row(s) were excluded because "
            "at least one group cell was missing or non-numeric "
            f"({blocks.excluded_missing_cells} missing and "
            f"{blocks.excluded_non_numeric_cells} non-numeric cell(s) in excluded rows)."
        )
    non_numeric = [group.title for group in result.group_summaries if group.non_numeric > 0]
    if non_numeric:
        sentences.append(
            "Non-numeric or non-finite cells were ignored for: "
            + ", ".join(f'"{title}"' for title in non_numeric)
            + "."
        )
    return " ".join(sentences)
