"""Plain-language summaries for one-way ANOVA."""

from __future__ import annotations

from app.stats.one_way_anova_models import OneWayAnovaResult


def _fmt(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.6g}"


def _test_label(test: str) -> str:
    if test == "ordinary":
        return "Ordinary one-way ANOVA"
    if test == "welch":
        return "Welch one-way ANOVA"
    return "Brown-Forsythe one-way ANOVA"


def summarize_one_way_anova(result: OneWayAnovaResult) -> str:
    group_parts = [
        f'"{group.title}" (n = {group.n}, mean = {_fmt(group.mean)}, SD = {_fmt(group.sd)})'
        for group in result.group_summaries
    ]
    sentences = [
        f"{_test_label(result.params.test)} compared {len(result.groups)} groups: "
        + "; ".join(group_parts)
        + "."
    ]
    omnibus = result.omnibus
    if not omnibus.available:
        sentences.append(
            f"The omnibus test could not be computed: {omnibus.note or 'insufficient data'}."
        )
    else:
        rejected = omnibus.p_value is not None and omnibus.p_value <= result.params.alpha
        sentences.append(
            f"F({_fmt(omnibus.df1)}, {_fmt(omnibus.df2)}) = {_fmt(omnibus.statistic)}, "
            f"p = {_fmt(omnibus.p_value)}, alpha = {result.params.alpha:g}: "
            f"{'reject' if rejected else 'do not reject'} the null hypothesis of equal "
            "group means."
        )
        effect_parts = [f"eta squared = {_fmt(omnibus.eta_squared)}"]
        if omnibus.omega_squared is not None:
            effect_parts.append(f"omega squared = {_fmt(omnibus.omega_squared)}")
        sentences.append("Effect size: " + ", ".join(effect_parts) + ".")
        if omnibus.method == "welch":
            sentences.append(
                "Omega squared is not defined for Welch ANOVA; eta squared is "
                "reported descriptively."
            )
    if result.homogeneity.available and result.homogeneity.p_value is not None:
        if result.params.test == "ordinary":
            if result.homogeneity.p_value < result.params.alpha:
                sentences.append(
                    "Bartlett's test rejected equal variances at alpha = "
                    f"{result.params.alpha:g} (p = "
                    f"{_fmt(result.homogeneity.p_value)}); consider Welch ANOVA."
                )
            else:
                sentences.append(
                    "Bartlett's test did not reject equal variances at alpha = "
                    f"{result.params.alpha:g} (p = "
                    f"{_fmt(result.homogeneity.p_value)})."
                )
        else:
            label = "Welch ANOVA" if result.params.test == "welch" else "Brown-Forsythe ANOVA"
            sentences.append(
                "Bartlett's test p = "
                f"{_fmt(result.homogeneity.p_value)} is reported for reference; "
                f"{label} does not assume equal variances."
            )
    rejected_normality = [
        group.title
        for group in result.group_summaries
        if group.normality.available
        and group.normality.p_value is not None
        and group.normality.p_value < result.params.alpha
    ]
    if rejected_normality:
        sentences.append(
            "Note: Shapiro-Wilk rejected normality at alpha = "
            f"{result.params.alpha:g} for: "
            + ", ".join(f'"{title}"' for title in rejected_normality)
            + "."
        )
    non_numeric = [group.title for group in result.group_summaries if group.non_numeric > 0]
    if non_numeric:
        sentences.append(
            "Non-numeric or non-finite cells were ignored for: "
            + ", ".join(f'"{title}"' for title in non_numeric)
            + "."
        )
    return " ".join(sentences)
