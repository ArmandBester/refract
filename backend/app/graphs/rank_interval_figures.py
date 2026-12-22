"""Plotly figure builder for Dunn/Nemenyi mean-rank difference intervals."""

from __future__ import annotations

from app.graphs.bracket_models import PosthocBracketSource
from app.graphs.brackets import RankDifferenceInterval
from app.graphs.models import FigurePayload, GraphInputError, GraphStyle, SignificanceBracket
from app.graphs.posthoc_interval_figures import build_interval_figure

__all__ = ["build_rank_interval_figure"]


def build_rank_interval_figure(
    intervals: list[RankDifferenceInterval],
    style: GraphStyle,
    *,
    significance_brackets: list[SignificanceBracket],
    bracket_source: PosthocBracketSource | None,
) -> tuple[FigurePayload, list[str]]:
    """Build a horizontal mean-rank difference plot with confidence intervals."""
    if significance_brackets:
        raise GraphInputError(
            "Manual significance brackets are not supported for rank-interval graphs."
        )
    if bracket_source is None:
        raise GraphInputError("Rank-interval graphs require bracket_source with Dunn or Nemenyi.")
    if bracket_source.analysis not in {"dunn-posthoc", "nemenyi"}:
        raise GraphInputError("Rank-interval graphs require Dunn or Nemenyi.")
    confidence_percent = f"{float(bracket_source.params.confidence_level) * 100:g}%"
    interval_type = "Pointwise" if bracket_source.analysis == "dunn-posthoc" else "Simultaneous"
    labels = [f"{interval.group_a_title} vs {interval.group_b_title}" for interval in intervals]
    return build_interval_figure(
        labels=labels,
        estimates=[interval.mean_rank_difference for interval in intervals],
        ci_lowers=[interval.ci_lower for interval in intervals],
        ci_uppers=[interval.ci_upper for interval in intervals],
        style=style,
        axis_title="Mean rank difference",
        estimate_label="Mean rank difference",
        interval_label=f"{interval_type} {confidence_percent} CI",
        empty_note="No mean-rank differences could be computed for these data.",
    )
