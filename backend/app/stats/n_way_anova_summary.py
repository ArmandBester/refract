"""Plain-language summary for N-way ANOVA."""

from __future__ import annotations

from app.stats.n_way_anova_models import NWayAnovaResult


def _fmt(value: float | None) -> str:
    if value is None:
        return ""
    return f"{value:.6g}"


def summarize_n_way_anova(result: NWayAnovaResult) -> str:
    factors_text = ", ".join(
        f"{factor.column} ({', '.join(factor.levels)})" for factor in result.factors
    )
    parts = [
        f"{len(result.factors)}-way ANOVA with response {result.response_title} "
        f"and factors {factors_text}."
    ]
    for effect in result.effects:
        if not effect.factor_indices or effect.p_value is None:
            continue
        decision = "significant" if effect.p_value <= result.params.alpha else "not significant"
        parts.append(
            f"{effect.source}: F = {_fmt(effect.statistic)}, p = {_fmt(effect.p_value)}, "
            f"partial eta squared = {_fmt(effect.partial_eta_squared)}, "
            f"{decision} at alpha {_fmt(result.params.alpha)}."
        )
    return " ".join(parts)
