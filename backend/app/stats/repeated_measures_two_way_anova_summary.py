"""Plain-language summaries for repeated-measures two-way ANOVA."""

from __future__ import annotations

from app.stats.repeated_measures_two_way_anova_models import (
    RepeatedMeasuresTwoWayAnovaEffect,
    RepeatedMeasuresTwoWayAnovaResult,
)


def _fmt(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.6g}"


def _effect_sentence(
    label: str,
    effect: RepeatedMeasuresTwoWayAnovaEffect | None,
    *,
    error_df: int | None,
    alpha: float,
) -> str:
    if effect is None:
        return f"{label} is not available."
    if effect.statistic is None or effect.p_value is None:
        note = effect.note or "insufficient data"
        return f"{label} could not be computed: {note}."
    rejected = effect.p_value <= alpha
    decision = "reject the null hypothesis" if rejected else "do not reject the null hypothesis"
    return (
        f"{label}: F({effect.df}, {error_df}) = {_fmt(effect.statistic)}, "
        f"p = {_fmt(effect.p_value)}, partial eta squared = "
        f"{_fmt(effect.partial_eta_squared)}, alpha = {alpha:g}: {decision}."
    )


def _sphericity_sentences(result: RepeatedMeasuresTwoWayAnovaResult) -> list[str]:
    sphericity = result.sphericity
    if len(result.factor_b_levels) == 2:
        return [
            "Sphericity for Factor B holds automatically with two within-subjects "
            "conditions, so no correction is needed."
        ]
    if not sphericity.available:
        note = sphericity.note or "sphericity diagnostics are not available"
        return [f"Sphericity diagnostics: {note}"]
    sentences: list[str] = []
    if sphericity.mauchly_available:
        sentences.append(
            f"Mauchly's test of sphericity used the pooled within-group covariance: "
            f"W = {_fmt(sphericity.mauchly_w)}, df = {sphericity.mauchly_df}, "
            f"p = {_fmt(sphericity.mauchly_p_value)}."
        )
    else:
        sentences.append(
            "Mauchly's test of sphericity was not available; epsilon estimates are reported."
        )
    gg = sphericity.greenhouse_geisser
    hf = sphericity.huynh_feldt
    sentences.append(
        "Sphericity corrections for Factor B: Greenhouse-Geisser epsilon = "
        f"{_fmt(gg.epsilon)}, corrected p = {_fmt(gg.factor_b_p_value)}; "
        f"Huynh-Feldt epsilon = {_fmt(hf.epsilon)}, corrected p = "
        f"{_fmt(hf.factor_b_p_value)}. For the A x B interaction: "
        f"Greenhouse-Geisser corrected p = {_fmt(gg.interaction_p_value)}; "
        f"Huynh-Feldt corrected p = {_fmt(hf.interaction_p_value)}."
    )
    if sphericity.mauchly_p_value is not None and sphericity.mauchly_p_value < result.params.alpha:
        sentences.append(
            "Mauchly's test rejected sphericity at alpha = "
            f"{result.params.alpha:g}; prefer a corrected p-value for the within-subject "
            "tests."
        )
    return sentences


def summarize_repeated_measures_two_way_anova(
    result: RepeatedMeasuresTwoWayAnovaResult,
) -> str:
    effects = {effect.source: effect for effect in result.effects}
    between_error = effects.get("Error (Subjects within A)")
    within_error = effects.get("Error (B x Subjects within A)")
    between_error_df = between_error.df if between_error is not None else None
    within_error_df = within_error.df if within_error is not None else None

    a_levels = ", ".join(f'"{level}"' for level in result.factor_a_levels)
    b_levels = ", ".join(f'"{level}"' for level in result.factor_b_levels)
    sizes = ", ".join(
        f'"{group.title}" (n = {group.subjects_used})' for group in result.rows.groups
    )
    sentences = [
        "Repeated-measures two-way ANOVA (mixed design) compared Factor A "
        f"({a_levels}) between subjects and Factor B ({b_levels}) within subjects: "
        f"{result.rows.subjects_used} complete subject(s) in {len(result.rows.groups)} "
        f"Factor A group(s), with subjects per group {sizes}."
    ]
    alpha = result.params.alpha
    sentences.append(
        _effect_sentence(
            "Factor A (between subjects)",
            effects.get("Factor A (between subjects)"),
            error_df=between_error_df,
            alpha=alpha,
        )
    )
    sentences.append(
        _effect_sentence(
            "Factor B (within subjects)",
            effects.get("Factor B (within subjects)"),
            error_df=within_error_df,
            alpha=alpha,
        )
    )
    sentences.append(
        _effect_sentence(
            "A x B interaction",
            effects.get("A x B interaction"),
            error_df=within_error_df,
            alpha=alpha,
        )
    )
    sentences.append(
        "Partial eta squared for Factor A uses the subjects-within-A error; "
        "for Factor B and the interaction it uses the within-subject error."
    )
    sentences.extend(_sphericity_sentences(result))
    rows = result.rows
    if rows.excluded_rows > 0:
        sentences.append(
            f"{rows.excluded_rows} subject row(s) were excluded because at least one "
            "Factor B cell was missing or non-numeric "
            f"({rows.excluded_missing_cells} missing and "
            f"{rows.excluded_non_numeric_cells} non-numeric cell(s) in excluded rows)."
        )
    non_numeric = sorted(
        {cell.factor_a_level for cell in result.cell_summaries if cell.non_numeric > 0}
    )
    if non_numeric:
        sentences.append(
            "Non-numeric or non-finite cells were ignored in Factor A group(s): "
            + ", ".join(f'"{title}"' for title in non_numeric)
            + "."
        )
    return " ".join(sentences)
