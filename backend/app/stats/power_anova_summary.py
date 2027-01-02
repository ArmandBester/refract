"""Plain-language summary for ANOVA power and sample size."""

from __future__ import annotations

from app.stats.power_anova_models import PowerAnovaResult


def build_power_anova_summary(result: PowerAnovaResult) -> str:
    if result.solved_for == "n":
        n_text = f"{result.n:.2f}" if result.n is not None else "an unknown number"
        power_text = f"{result.power:.1%}" if result.power is not None else "the target"
        return (
            f"For a {result.groups}-group ANOVA with Cohen's f = {result.effect_size:.3g}, "
            f"alpha = {result.alpha:.3g}, and power = {power_text}, you need about "
            f"{n_text} observations per group."
        )
    power_text = f"{result.power:.1%}" if result.power is not None else "an unknown power"
    n_text = f"{result.n:.2f}" if result.n is not None else "the given"
    return (
        f"With {n_text} observations per group, a {result.groups}-group ANOVA with "
        f"Cohen's f = {result.effect_size:.3g} and alpha = {result.alpha:.3g} "
        f"has power of about {power_text}."
    )
