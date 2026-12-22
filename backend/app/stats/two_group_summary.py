"""Plain-language summaries for two-group comparisons."""

from __future__ import annotations

from app.stats.two_group_models import GroupSummaryResult, TwoGroupResult, TwoGroupTestResult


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


def _method_phrase(method: str | None) -> str:
    if method == "exact":
        return "exact conditional distribution"
    if method == "normal_approximation":
        return "normal approximation"
    if method == "asymptotic":
        return "asymptotic distribution"
    return "not specified"


def _group_headline(group: GroupSummaryResult, role: str) -> str:
    return (
        f'Group {role} "{group.title}" (n = {group.n}, {group.missing} missing, '
        f"{group.non_numeric} non-numeric): mean = {_fmt(group.mean)}, "
        f"SD = {_fmt(group.sd)}, median = {_fmt(group.median)}."
    )


def _paired_headline(result: TwoGroupResult) -> str:
    paired = result.paired
    if paired is None:
        return ""
    return (
        f"Paired rows: {paired.pairs_used} of {paired.total_rows} rows were complete; "
        f"{paired.excluded_rows} row(s) were excluded with {paired.excluded_missing_cells} "
        f"missing and {paired.excluded_non_numeric_cells} non-numeric cell(s). "
        f"Difference (A - B): mean = {_fmt(paired.mean_difference)}, "
        f"SD = {_fmt(paired.sd_difference)}, median = {_fmt(paired.median_difference)}."
    )


def _t_sentence(result: TwoGroupResult, test: TwoGroupTestResult) -> str:
    name = {
        "student_t": "Student two-sample t test",
        "welch_t": "Welch two-sample t test",
        "paired_t": "Paired t test",
    }[result.params.test]
    if not test.available:
        return f"{name} unavailable: {test.note or 'insufficient data'}."
    confidence = result.params.confidence_level * 100
    kind = "two-sided" if result.params.alternative == "two-sided" else "one-sided"
    interval = _interval_phrase(test.ci_lower, test.ci_upper, confidence, kind)
    if result.params.test == "paired_t":
        direction = "paired A - B differences"
        effect_label = "Cohen's d (paired)"
    else:
        direction = f"{result.group_a.title} minus {result.group_b.title}"
        effect_label = "Cohen's d"
    return (
        f"{name} ({direction}, {_alternative_phrase(result.params.alternative)}): "
        f"t = {_fmt(test.statistic)}, df = {_fmt(test.df)}, p = {_fmt(test.p_value)}; "
        f"mean difference = {_fmt(test.estimate)} with {interval}; "
        f"{effect_label} = {_fmt(test.effect_size)}."
    )


def _mann_whitney_sentence(result: TwoGroupResult, test: TwoGroupTestResult) -> str:
    if not test.available:
        return f"Mann-Whitney U test unavailable: {test.note or 'insufficient data'}."
    achieved = test.achieved_confidence_level or result.params.confidence_level
    interval_kind = "exact" if test.ci_method == "exact" else "normal-approximation"
    interval = _interval_phrase(test.ci_lower, test.ci_upper, achieved * 100, interval_kind)
    parts = [
        f"Mann-Whitney U test (A vs B, {_alternative_phrase(result.params.alternative)}): "
        f"U = {_fmt(test.statistic)}, p = {_fmt(test.p_value)} "
        f"({_method_phrase(test.method)}); Hodges-Lehmann estimate = {_fmt(test.estimate)} "
        f"with {interval}; rank-biserial r = {_fmt(test.effect_size)}"
    ]
    if test.n_used is not None:
        parts.append(f"; n = {test.n_used}")
    if test.z is not None:
        parts.append(f"; z = {_fmt(test.z)}")
    if test.ties:
        parts.append("; ties present")
    parts.append(".")
    return "".join(parts)


def _wilcoxon_sentence(result: TwoGroupResult, test: TwoGroupTestResult) -> str:
    if not test.available:
        return f"Wilcoxon signed-rank test unavailable: {test.note or 'insufficient data'}."
    method = "exact conditional distribution" if test.method == "exact" else "normal approximation"
    confidence = test.achieved_confidence_level or result.params.confidence_level
    interval_kind = "exact" if test.ci_method == "exact" else "normal-approximation"
    interval = _interval_phrase(test.ci_lower, test.ci_upper, confidence * 100, interval_kind)
    parts = [
        f"Wilcoxon signed-rank test on paired differences (A - B, "
        f"{_alternative_phrase(result.params.alternative)}): V = {_fmt(test.statistic)}, "
        f"p = {_fmt(test.p_value)} ({method}); Hodges-Lehmann estimate = "
        f"{_fmt(test.estimate)} with {interval}; rank-biserial r = "
        f"{_fmt(test.effect_size)}"
    ]
    if test.n_used is not None:
        parts.append(f"; nonzero differences used = {test.n_used}")
    if test.zeros:
        parts.append(f"; zero differences discarded = {test.zeros}")
    if test.ties:
        parts.append("; ties present")
    parts.append(".")
    return "".join(parts)


def _ks_sentence(result: TwoGroupResult, test: TwoGroupTestResult) -> str:
    if not test.available:
        return f"Kolmogorov-Smirnov test unavailable: {test.note or 'insufficient data'}."
    parts = [
        f"Two-sample Kolmogorov-Smirnov test (A vs B, "
        f"{_alternative_phrase(result.params.alternative)}): D = {_fmt(test.statistic)}, "
        f"p = {_fmt(test.p_value)} ({_method_phrase(test.method)})"
    ]
    if test.n_used is not None:
        parts.append(f"; n = {test.n_used}")
    if test.ties:
        parts.append("; ties present so the asymptotic p-value is used")
    parts.append(".")
    return "".join(parts)


def _test_sentence(result: TwoGroupResult) -> str:
    test = result.test
    if result.params.test in {"student_t", "welch_t", "paired_t"}:
        return _t_sentence(result, test)
    if result.params.test == "mann_whitney":
        return _mann_whitney_sentence(result, test)
    if result.params.test == "wilcoxon":
        return _wilcoxon_sentence(result, test)
    return _ks_sentence(result, test)


def summarize_two_group(result: TwoGroupResult) -> str:
    """Return a plain-language summary of groups, exclusions, test, and interval."""
    sentences = [
        _group_headline(result.group_a, "A"),
        _group_headline(result.group_b, "B"),
    ]
    paired_sentence = _paired_headline(result)
    if paired_sentence:
        sentences.append(paired_sentence)
    sentences.append(_test_sentence(result))
    test = result.test
    if test.note:
        sentences.append(f"Note: {test.note}")
    group_notes: list[str] = []
    for group in (result.group_a, result.group_b):
        for note in group.notes:
            if note not in group_notes:
                group_notes.append(note)
    if group_notes:
        sentences.append("Notes: " + " ".join(group_notes))
    return " ".join(sentences)
