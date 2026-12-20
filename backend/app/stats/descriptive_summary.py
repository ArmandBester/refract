from __future__ import annotations

from app.stats.descriptive_models import ColumnStats, DescriptiveParams


def _fmt(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.6g}"


def _normality_sentence(column: ColumnStats, alpha: float) -> str:
    sentences: list[str] = []
    if column.shapiro_wilk.available and column.shapiro_wilk.p_value is not None:
        p = column.shapiro_wilk.p_value
        verdict = "evidence of non-normality" if p < alpha else "no evidence of non-normality"
        sentences.append(
            f"Shapiro-Wilk W = {_fmt(column.shapiro_wilk.statistic)}, "
            f"p = {_fmt(p)} ({verdict} at alpha = {alpha})."
        )
    if column.d_agostino_k2.available and column.d_agostino_k2.p_value is not None:
        p = column.d_agostino_k2.p_value
        verdict = "evidence of non-normality" if p < alpha else "no evidence of non-normality"
        sentences.append(
            f"D'Agostino K² = {_fmt(column.d_agostino_k2.statistic)}, "
            f"p = {_fmt(p)} ({verdict} at alpha = {alpha})."
        )
    if column.anderson_darling.available and column.anderson_darling.statistic is not None:
        critical_5 = next(
            (
                item.value
                for item in column.anderson_darling.critical_values
                if abs(item.significance - 0.05) < 1e-12
            ),
            None,
        )
        exceeds = critical_5 is not None and column.anderson_darling.statistic > critical_5
        sentences.append(
            f"Anderson-Darling A² = {_fmt(column.anderson_darling.statistic)} "
            f"(5% critical value {_fmt(critical_5)}; "
            + ("exceeds it, suggesting non-normality)." if exceeds else "below it).")
        )
    if column.kolmogorov_smirnov.available and column.kolmogorov_smirnov.p_value is not None:
        p = column.kolmogorov_smirnov.p_value
        verdict = "evidence of non-normality" if p < alpha else "no evidence of non-normality"
        sentences.append(
            f"Kolmogorov-Smirnov D = {_fmt(column.kolmogorov_smirnov.statistic)}, "
            f"p = {_fmt(p)} ({verdict} at alpha = {alpha})."
        )
    if not sentences:
        note = column.shapiro_wilk.note or "insufficient data"
        sentences.append(f"Normality tests unavailable: {note}.")
    return " ".join(sentences)


def _grubbs_sentence(column: ColumnStats) -> str:
    grubbs = column.grubbs
    if not grubbs.available or grubbs.statistic is None:
        return f"Grubbs test unavailable: {grubbs.note or 'insufficient data'}."
    if grubbs.is_outlier and grubbs.row_index is not None:
        return (
            f"Grubbs test: G = {_fmt(grubbs.statistic)}, critical value = "
            f"{_fmt(grubbs.critical_value)} at alpha = {grubbs.alpha}, p = "
            f"{_fmt(grubbs.p_value)}; outlier detected at row {grubbs.row_index + 1} "
            f"(value {_fmt(grubbs.value)})."
        )
    return (
        f"Grubbs test: G = {_fmt(grubbs.statistic)}, critical value = "
        f"{_fmt(grubbs.critical_value)} at alpha = {grubbs.alpha}, p = "
        f"{_fmt(grubbs.p_value)}; no outlier detected."
    )


def summarize_descriptive(params: DescriptiveParams, columns: list[ColumnStats]) -> str:
    """Generate plain-language results text for every column."""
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
        descriptive = (
            f'"{column.title}" (n = {column.n}, {column.missing} missing, '
            f"{column.non_numeric} non-numeric): mean = {_fmt(column.mean)}, "
            f"SD = {_fmt(column.sd)}, SEM = {_fmt(column.sem)}, "
            f"{params.confidence_level * 100:g}% CI [{_fmt(column.ci_lower)}, "
            f"{_fmt(column.ci_upper)}]; median = {_fmt(column.median)} "
            f"(Q1 = {_fmt(column.q1)}, Q3 = {_fmt(column.q3)}); range "
            f"[{_fmt(column.min)}, {_fmt(column.max)}]."
        )
        extra: list[str] = []
        if column.geometric_mean is not None:
            extra.append(f"Geometric mean = {_fmt(column.geometric_mean)}.")
        if column.cv_percent is not None:
            extra.append(f"CV = {_fmt(column.cv_percent)}%.")
        sentences = [
            descriptive,
            _normality_sentence(column, params.alpha),
            _grubbs_sentence(column),
        ]
        if extra:
            sentences.insert(1, " ".join(extra))
        if column.notes:
            sentences.append("Notes: " + " ".join(column.notes))
        paragraphs.append(" ".join(sentences))
    return "\n\n".join(paragraphs)
