"""Plain-language summaries for one-way repeated-measures ANOVA."""

from __future__ import annotations

from app.stats.repeated_measures_anova_models import RepeatedMeasuresAnovaResult


def _fmt(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.6g}"


def _sphericity_sentences(result: RepeatedMeasuresAnovaResult) -> list[str]:
    sphericity = result.sphericity
    if not sphericity.available:
        note = sphericity.note or "sphericity diagnostics are not available"
        return [f"Sphericity diagnostics: {note}"]
    if len(result.groups) == 2:
        return [
            "With two conditions, sphericity holds automatically, so no sphericity "
            "correction is needed."
        ]
    sentences: list[str] = []
    if sphericity.mauchly_available:
        sentences.append(
            f"Mauchly's test of sphericity: W = {_fmt(sphericity.mauchly_w)}, "
            f"df = {sphericity.mauchly_df}, p = {_fmt(sphericity.mauchly_p_value)}."
        )
    else:
        sentences.append(
            "Mauchly's test of sphericity was not available; epsilon estimates are reported."
        )
    sentences.append(
        "Sphericity corrections: "
        f"Greenhouse-Geisser epsilon = {_fmt(sphericity.greenhouse_geisser_epsilon)} "
        f"(corrected p = {_fmt(sphericity.greenhouse_geisser_p_value)}); "
        f"Huynh-Feldt epsilon = {_fmt(sphericity.huynh_feldt_epsilon)} "
        f"(corrected p = {_fmt(sphericity.huynh_feldt_p_value)})."
    )
    if sphericity.mauchly_p_value is not None and sphericity.mauchly_p_value < result.params.alpha:
        sentences.append(
            "Mauchly's test rejected sphericity at alpha = "
            f"{result.params.alpha:g}; prefer a corrected p-value."
        )
    return sentences


def summarize_repeated_measures_anova(result: RepeatedMeasuresAnovaResult) -> str:
    group_parts = [
        (f'"{group.title}" (n = {group.n}, mean = {_fmt(group.mean)}, SD = {_fmt(group.sd)})')
        for group in result.group_summaries
    ]
    sentences = [
        "One-way repeated-measures ANOVA compared "
        f"{len(result.groups)} conditions across {result.rows.subjects_used} complete "
        "subject(s): " + "; ".join(group_parts) + "."
    ]
    omnibus = result.omnibus
    if not omnibus.available:
        sentences.append(
            "The repeated-measures ANOVA could not be computed: "
            f"{omnibus.note or 'insufficient data'}."
        )
    else:
        assert omnibus.p_value is not None
        rejected = omnibus.p_value <= result.params.alpha
        decision = (
            "reject the null hypothesis of no condition effect"
            if rejected
            else "do not reject the null hypothesis of no condition effect"
        )
        sentences.append(
            f"F({omnibus.df1}, {omnibus.df2}) = {_fmt(omnibus.statistic)}, "
            f"p = {_fmt(omnibus.p_value)}, alpha = {result.params.alpha:g}: "
            f"{decision}."
        )
        sentences.append(
            "Effect size: partial eta squared = "
            f"{_fmt(omnibus.partial_eta_squared)}, computed as SS_conditions / "
            "(SS_conditions + SS_error)."
        )
    sentences.extend(_sphericity_sentences(result))
    if len(result.groups) == 2:
        sentences.append(
            "With two conditions, the repeated-measures F test is equivalent to a paired t test."
        )
    rows = result.rows
    if rows.excluded_rows > 0:
        sentences.append(
            f"{rows.excluded_rows} of {rows.total_rows} row(s) were excluded because "
            "at least one condition cell was missing or non-numeric "
            f"({rows.excluded_missing_cells} missing and "
            f"{rows.excluded_non_numeric_cells} non-numeric cell(s) in excluded rows)."
        )
    non_numeric = [group.title for group in result.group_summaries if group.non_numeric > 0]
    if non_numeric:
        sentences.append(
            "Non-numeric or non-finite cells were ignored for: "
            + ", ".join(f'"{title}"' for title in non_numeric)
            + "."
        )
    return " ".join(sentences)
