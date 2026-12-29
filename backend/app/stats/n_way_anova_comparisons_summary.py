"""Plain-language summary for N-way ANOVA comparisons."""

from __future__ import annotations

from app.stats.n_way_anova_comparisons_models import (
    NWayAnovaComparison,
    NWayAnovaComparisonsResult,
)


def _fmt(value: float | None) -> str:
    if value is None:
        return ""
    return f"{value:.6g}"


def _confidence_text(value: float) -> str:
    return f"{value * 100:.6g}%"


def _comparison_label(comparison: NWayAnovaComparison) -> str:
    return f"{' / '.join(comparison.margin_levels_a)} vs {' / '.join(comparison.margin_levels_b)}"


def _group_label(comparison: NWayAnovaComparison) -> str:
    label = comparison.source
    if comparison.by_source:
        label += f" within {comparison.by_source}"
    if comparison.by_levels:
        label += f" = {' / '.join(comparison.by_levels)}"
    return label


def summarize_n_way_anova_comparisons(result: NWayAnovaComparisonsResult) -> str:
    factors_text = ", ".join(
        f"{factor.column} ({', '.join(factor.levels)})" for factor in result.factors
    )
    confidence_text = _confidence_text(result.params.confidence_level)
    parts = [
        f"Pairwise comparisons after {len(result.factors)}-way ANOVA with response "
        f"{result.response_title} and factors {factors_text}, using "
        f"{result.params.weights} weights. {result.params.adjustment.title()} adjusted "
        f"p-values are computed within each by group; confidence intervals are plain "
        f"{confidence_text} intervals and are not adjusted for multiple comparisons."
    ]
    group_order: list[tuple[int, tuple[int, ...]]] = []
    grouped: dict[tuple[int, tuple[int, ...]], list[NWayAnovaComparison]] = {}
    for comparison in result.comparisons:
        key = (comparison.request_index, tuple(comparison.by_level_indices))
        if key not in grouped:
            grouped[key] = []
            group_order.append(key)
        grouped[key].append(comparison)
    for key in group_order:
        rows = grouped[key]
        label = _group_label(rows[0])
        entries: list[str] = []
        for comparison in rows:
            comparison_label = _comparison_label(comparison)
            if not comparison.available:
                entries.append(f"{comparison_label} = not estimable")
                continue
            entries.append(
                f"{comparison_label} = {_fmt(comparison.estimate)} "
                f"(CI {_fmt(comparison.ci_lower)} to {_fmt(comparison.ci_upper)}, "
                f"raw p = {_fmt(comparison.p_value)}, "
                f"adjusted p = {_fmt(comparison.p_value_adjusted)})"
            )
        parts.append(f"{label}: " + "; ".join(entries) + ".")
    unavailable = result.adjustment.unavailable_comparisons
    if unavailable:
        parts.append(
            f"{unavailable} of {result.adjustment.total_comparisons} comparison(s) were "
            "not estimable; see the notes. Unavailable comparisons are excluded from "
            "the adjustment family."
        )
    else:
        parts.append("All requested comparisons were estimable.")
    return " ".join(parts)
