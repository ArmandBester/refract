"""Plain-language summary for chi-square power and sample size."""

from __future__ import annotations

from app.stats.power_chisq_models import PowerChiSquareResult


def build_power_chisq_summary(result: PowerChiSquareResult) -> str:
    if result.solved_for == "n":
        n_text = f"{result.n:.2f}" if result.n is not None else "an unknown number"
        power_text = f"{result.power:.1%}" if result.power is not None else "the target"
        return (
            f"For a chi-square test with Cohen's w = {result.effect_size:.3g}, "
            f"df = {result.df}, alpha = {result.alpha:.3g}, and power = {power_text}, "
            f"you need about {n_text} observations."
        )
    power_text = f"{result.power:.1%}" if result.power is not None else "an unknown power"
    n_text = f"{result.n:.2f}" if result.n is not None else "the given"
    return (
        f"With {n_text} observations, a chi-square test with Cohen's w = "
        f"{result.effect_size:.3g}, df = {result.df}, and alpha = {result.alpha:.3g} "
        f"has power of about {power_text}."
    )
