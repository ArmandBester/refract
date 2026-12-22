"""Plotly figure builder for post-hoc Hedges' g effect-size interval plots."""

from __future__ import annotations

from app.graphs.bracket_models import PosthocBracketSource
from app.graphs.brackets import EffectSizeInterval
from app.graphs.models import FigurePayload, GraphInputError, GraphStyle, SignificanceBracket
from app.graphs.posthoc_interval_figures import build_interval_figure

__all__ = ["build_effect_size_figure"]


def build_effect_size_figure(
    intervals: list[EffectSizeInterval],
    style: GraphStyle,
    *,
    significance_brackets: list[SignificanceBracket],
    bracket_source: PosthocBracketSource | None,
) -> tuple[FigurePayload, list[str]]:
    """Build a horizontal Hedges' g interval plot with a zero reference line."""
    if significance_brackets:
        raise GraphInputError(
            "Manual significance brackets are not supported for effect-size graphs."
        )
    if bracket_source is None:
        raise GraphInputError(
            "Effect-size graphs require bracket_source with a mean-comparison post-hoc method."
        )
    if bracket_source.analysis in {"dunn-posthoc", "nemenyi"}:
        raise GraphInputError("Effect-size graphs require a mean-comparison post-hoc method.")
    confidence_percent = f"{float(bracket_source.params.confidence_level) * 100:g}%"
    labels = [f"{interval.group_a_title} vs {interval.group_b_title}" for interval in intervals]
    return build_interval_figure(
        labels=labels,
        estimates=[interval.effect_size for interval in intervals],
        ci_lowers=[interval.ci_lower for interval in intervals],
        ci_uppers=[interval.ci_upper for interval in intervals],
        style=style,
        axis_title="Hedges' g",
        estimate_label="Hedges' g",
        interval_label=f"{confidence_percent} CI",
        empty_note="No effect sizes could be computed for these data.",
    )
