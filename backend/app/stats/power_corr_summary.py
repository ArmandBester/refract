"""Plain-language summary for correlation power and sample size."""

from __future__ import annotations

from app.stats.power_corr_models import PowerCorrelationResult


def build_power_corr_summary(result: PowerCorrelationResult) -> str:
    if result.solved_for == "n":
        n_text = f"{result.n:.2f}" if result.n is not None else "an unknown number"
        power_text = f"{result.power:.1%}" if result.power is not None else "the target"
        return (
            f"For a correlation test with r = {result.effect_size:.3g}, "
            f"alpha = {result.alpha:.3g}, and power = {power_text}, you need "
            f"about {n_text} observations."
        )
    power_text = f"{result.power:.1%}" if result.power is not None else "an unknown power"
    n_text = f"{result.n:.2f}" if result.n is not None else "the given"
    return (
        f"With {n_text} observations, a correlation test with r = "
        f"{result.effect_size:.3g} and alpha = {result.alpha:.3g} has power of "
        f"about {power_text}."
    )