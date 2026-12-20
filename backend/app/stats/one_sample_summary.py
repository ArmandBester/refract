"""Plain-language summaries for the one-sample t and Wilcoxon analyses."""

from __future__ import annotations

from app.stats.one_sample_models import (
    OneSampleColumnResult,
    OneSampleParams,
    TTestResult,
    WilcoxonResult,
)


def _fmt(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.6g}"


def _alternative_phrase(alternative: str) -> str:
    if alternative == "greater":
        return "greater than"
    if alternative == "less":
        return "less than"
    return "different from"


def _interval_phrase(
    lower: float | None,
    upper: float | None,
    confidence: float,
    kind: str,
) -> str:
    if lower is not None and upper is not None:
        return f"{confidence:g}% {kind} CI [{_fmt(lower)}, {_fmt(upper)}]"
    if lower is not None:
        return f"{confidence:g}% {kind} lower confidence bound {_fmt(lower)}"
    if upper is not None:
        return f"{confidence:g}% {kind} upper confidence bound {_fmt(upper)}"
    return f"{confidence:g}% {kind} CI not computable"


def _t_sentence(result: TTestResult, params: OneSampleParams) -> str:
    if not result.available:
        return f"One-sample t test unavailable: {result.note or 'insufficient data'}."
    confidence = params.confidence_level * 100
    interval = _interval_phrase(result.ci_lower, result.ci_upper, confidence, "two-sided")
    if params.alternative == "greater":
        interval = _interval_phrase(result.ci_lower, None, confidence, "one-sided")
    elif params.alternative == "less":
        interval = _interval_phrase(None, result.ci_upper, confidence, "one-sided")
    return (
        f"One-sample t test against {_fmt(params.null_value)} "
        f"({_alternative_phrase(params.alternative)}): t = {_fmt(result.statistic)}, "
        f"df = {result.df}, p = {_fmt(result.p_value)}; mean difference = "
        f"{_fmt(result.mean_difference)} with {interval}; "
        f"Cohen's d = {_fmt(result.effect_size)}."
    )


def _wilcoxon_sentence(result: WilcoxonResult, params: OneSampleParams) -> str:
    if not result.available:
        return f"Wilcoxon test unavailable: {result.note or 'insufficient data'}."
    method = (
        "exact conditional distribution" if result.method == "exact" else "normal approximation"
    )
    parts = [
        f"Wilcoxon signed-rank test against {_fmt(params.null_value)} "
        f"({_alternative_phrase(params.alternative)}): V = {_fmt(result.statistic)}, "
        f"p = {_fmt(result.p_value)} ({method}); "
        f"Hodges-Lehmann estimate = {_fmt(result.pseudo_median)}"
    ]
    if result.ci_lower is not None or result.ci_upper is not None:
        confidence = (
            result.achieved_confidence_level
            if result.achieved_confidence_level is not None
            else params.confidence_level
        )
        interval_kind = "exact" if result.ci_method == "exact" else "normal-approximation"
        confidence_text = f"{confidence * 100:g}"
        if result.ci_lower is not None and result.ci_upper is not None:
            interval = (
                f"{confidence_text}% {interval_kind} CI "
                f"[{_fmt(result.ci_lower)}, {_fmt(result.ci_upper)}]"
            )
        elif result.ci_lower is not None:
            interval = f"{confidence_text}% {interval_kind} lower bound {_fmt(result.ci_lower)}"
        else:
            interval = f"{confidence_text}% {interval_kind} upper bound {_fmt(result.ci_upper)}"
        parts.append(f" with {interval}")
    parts.append(f"; rank-biserial r = {_fmt(result.effect_size)}")
    if result.zeros:
        parts.append(f"; {result.zeros} zero difference(s) discarded")
    parts.append(".")
    return "".join(parts)


def summarize_one_sample(params: OneSampleParams, columns: list[OneSampleColumnResult]) -> str:
    if not columns:
        return "No columns were found."
    paragraphs: list[str] = []
    for column in columns:
        if column.n == 0:
            paragraphs.append(
                f'"{column.title}": no numeric values ({column.missing} empty, '
                f"{column.non_numeric} non-numeric)."
            )
            continue
        headline = (
            f'"{column.title}" (n = {column.n}, {column.missing} missing, '
            f"{column.non_numeric} non-numeric): mean = {_fmt(column.mean)}, "
            f"SD = {_fmt(column.sd)}, median = {_fmt(column.median)}."
        )
        if params.test == "t" and column.t_test is not None:
            test_sentence = _t_sentence(column.t_test, params)
        elif column.wilcoxon is not None:
            test_sentence = _wilcoxon_sentence(column.wilcoxon, params)
        else:
            test_sentence = "No test result was produced."
        sentences = [headline, test_sentence]
        if column.notes:
            sentences.append("Notes: " + " ".join(column.notes))
        paragraphs.append(" ".join(sentences))
    return "\n\n".join(paragraphs)
