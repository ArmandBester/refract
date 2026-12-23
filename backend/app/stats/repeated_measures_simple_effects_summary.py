"""Plain-language summaries for repeated-measures simple-effects tests."""

from __future__ import annotations

from app.stats.repeated_measures_simple_effects_models import (
    RepeatedMeasuresSimpleEffectsResult,
    SimpleEffectBetween,
    SimpleEffectWithin,
)

_ADJUSTMENT_LABELS: dict[str, str] = {
    "holm": "Holm",
    "bonferroni": "Bonferroni",
    "benjamini_hochberg": "Benjamini-Hochberg",
    "benjamini_krieger_yekutieli": "Benjamini-Krieger-Yekutieli",
}


def _fmt(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.6g}"


def _effect_sentence(
    heading: str,
    effect: SimpleEffectWithin | SimpleEffectBetween,
    *,
    alpha: float,
    factor: str,
) -> str:
    if effect.available and effect.statistic is not None and effect.p_value is not None:
        verdict = (
            f"reject the null hypothesis of no {factor} effect"
            if effect.p_value <= alpha
            else f"do not reject the null hypothesis of no {factor} effect"
        )
        return (
            f"{heading}: F({effect.df1}, {effect.df2}) = {_fmt(effect.statistic)}, "
            f"p = {_fmt(effect.p_value)}, partial eta squared = "
            f"{_fmt(effect.partial_eta_squared)}: {verdict}."
        )
    return f"{heading} could not be computed: {effect.note or 'insufficient data'}."


def summarize_repeated_measures_simple_effects(
    result: RepeatedMeasuresSimpleEffectsResult,
) -> str:
    params = result.params
    a_levels = ", ".join(f'"{level}"' for level in result.factor_a_levels)
    b_levels = ", ".join(f'"{level}"' for level in result.factor_b_levels)
    sizes = ", ".join(
        f'"{group.title}" (n = {group.subjects_used})' for group in result.rows.groups
    )
    if params.adjustment == "none":
        adjustment_sentence = "No multiple-comparison adjustment was applied."
    else:
        adjustment_sentence = (
            f"P-values were adjusted with {_ADJUSTMENT_LABELS[params.adjustment]} "
            "within each simple-effect family."
        )
    if params.error_term == "pooled":
        error_sentence = (
            "Simple main effects and pairwise comparisons used the pooled error "
            "terms from the mixed ANOVA: within-subject error for Factor B effects "
            "and paired comparisons, and pooled within-cells error for Factor A "
            "effects and unpaired comparisons."
        )
    else:
        error_sentence = (
            "Simple main effects and pairwise comparisons used separate error terms "
            "for each Factor A group or Factor B level."
        )
    sentences = [
        "Repeated-measures simple-effects analysis for a mixed design with "
        f"between-subjects Factor A ({a_levels}) and within-subjects Factor B "
        f"({b_levels}): {result.rows.subjects_used} complete subject(s) in "
        f"{len(result.rows.groups)} Factor A group(s), with subjects per group {sizes}. "
        f"{error_sentence} {adjustment_sentence} Confidence level "
        f"{params.confidence_level:g}, alpha {params.alpha:g}."
    ]

    for effect in result.simple_effects_b:
        sentences.append(
            _effect_sentence(
                f"Factor B simple effect within '{effect.factor_a_level}'",
                effect,
                alpha=params.alpha,
                factor="Factor B",
            )
        )
    for between_effect in result.simple_effects_a:
        sentences.append(
            _effect_sentence(
                f"Factor A simple effect at Factor B level '{between_effect.factor_b_level}'",
                between_effect,
                alpha=params.alpha,
                factor="Factor A",
            )
        )

    within_available = [item for item in result.within_comparisons if item.available]
    within_rejected = [item for item in within_available if item.rejected]
    within_unavailable = len(result.within_comparisons) - len(within_available)
    sentences.append(
        "Within-group comparisons (paired t tests of Factor B levels in each Factor A "
        f"group): {len(within_rejected)} of {len(within_available)} available "
        f"comparison(s) were significant at alpha = {params.alpha:g}"
        + (f"; {within_unavailable} comparison(s) were unavailable." if within_unavailable else ".")
    )
    between_available = [item for item in result.between_comparisons if item.available]
    between_rejected = [item for item in between_available if item.rejected]
    between_unavailable = len(result.between_comparisons) - len(between_available)
    sentences.append(
        "Between-group comparisons at each Factor B level (unpaired t tests of "
        f"Factor A groups): {len(between_rejected)} of {len(between_available)} "
        f"available comparison(s) were significant at alpha = {params.alpha:g}"
        + (
            f"; {between_unavailable} comparison(s) were unavailable."
            if between_unavailable
            else "."
        )
    )

    rows = result.rows
    if rows.excluded_rows > 0:
        sentences.append(
            f"{rows.excluded_rows} subject row(s) were excluded because at least one "
            "Factor B cell was missing or non-numeric "
            f"({rows.excluded_missing_cells} missing and "
            f"{rows.excluded_non_numeric_cells} non-numeric cell(s) in excluded rows)."
        )
    return " ".join(sentences)
