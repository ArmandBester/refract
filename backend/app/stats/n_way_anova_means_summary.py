"""Plain-language summary for N-way ANOVA model-adjusted means."""

from __future__ import annotations

from app.stats.n_way_anova_means_models import NWayAnovaMeansResult


def _fmt(value: float | None) -> str:
    if value is None:
        return ""
    return f"{value:.6g}"


def _confidence_text(value: float) -> str:
    return f"{value * 100:.6g}%"


def summarize_n_way_anova_means(result: NWayAnovaMeansResult) -> str:
    factors_text = ", ".join(
        f"{factor.column} ({', '.join(factor.levels)})" for factor in result.factors
    )
    parts = [
        f"Model-adjusted means using {result.params.weights} weights with "
        f"{_confidence_text(result.params.confidence_level)} confidence intervals for "
        f"{len(result.factors)}-way ANOVA with response {result.response_title} "
        f"and factors {factors_text}."
    ]
    margin_indices = sorted({mean.margin_index for mean in result.means})
    for margin_index in margin_indices:
        margin_means = [mean for mean in result.means if mean.margin_index == margin_index]
        if not margin_means:
            continue
        source = margin_means[0].source
        rows: list[str] = []
        for mean in margin_means:
            label = " / ".join(mean.levels)
            if not mean.available:
                rows.append(f"{label} = not estimable")
                continue
            rows.append(
                f"{label} = {_fmt(mean.estimate)} "
                f"(CI {_fmt(mean.ci_lower)} to {_fmt(mean.ci_upper)})"
            )
        parts.append(f"{source}: " + "; ".join(rows) + ".")
    unavailable = sum(1 for mean in result.means if not mean.available)
    if unavailable:
        parts.append(
            f"{unavailable} of {len(result.means)} adjusted mean(s) were not estimable; "
            "see the notes."
        )
    else:
        parts.append("All requested adjusted means were estimable.")
    return " ".join(parts)
