"""Plain-language summary for t-test power and sample size."""

from __future__ import annotations

from app.stats.power_ttest_models import PowerTTestResult


def build_power_ttest_summary(result: PowerTTestResult) -> str:
    test_label = {
        "one_sample": "one-sample",
        "paired": "paired",
        "two_sample": "two-sample",
    }[result.test_type]
    if result.solved_for == "n":
        n_text = f"{result.n:.2f}" if result.n is not None else "an unknown number"
        power_text = f"{result.power:.1%}" if result.power is not None else "the target"
        return (
            f"For a {test_label} t test with Cohen's d = {result.effect_size:.3g}, "
            f"alpha = {result.alpha:.3g}, and power = {power_text}, you need about "
            f"{n_text} observations per group."
        )
    power_text = f"{result.power:.1%}" if result.power is not None else "an unknown power"
    n_text = f"{result.n:.2f}" if result.n is not None else "the given"
    return (
        f"With {n_text} observations per group, a {test_label} t test with "
        f"Cohen's d = {result.effect_size:.3g} and alpha = {result.alpha:.3g} "
        f"has power of about {power_text}."
    )
