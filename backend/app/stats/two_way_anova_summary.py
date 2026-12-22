"""Plain-language summary for two-way ANOVA."""

from __future__ import annotations

from app.stats.two_way_anova_models import TwoWayAnovaResult


def summarize_two_way_anova(result: TwoWayAnovaResult) -> str:
    a = ", ".join(result.factor_a_levels)
    b = ", ".join(result.factor_b_levels)
    effects = {effect.source: effect for effect in result.effects}
    parts = [
        f"Two-way ANOVA with Factor A ({a}) and Factor B ({b})."
    ]
    for source in ("Factor A", "Factor B", "A x B interaction"):
        effect = effects.get(source)
        if effect is not None and effect.p_value is not None:
            decision = "significant" if effect.p_value <= result.params.alpha else "not significant"
            parts.append(
                f"{source}: F = {effect.statistic}, p = {effect.p_value}, "
                f"partial eta squared = {effect.partial_eta_squared}, "
                f"{decision} at alpha {result.params.alpha}."
            )
    return " ".join(parts)
