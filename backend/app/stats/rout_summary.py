"""Plain-language summaries for the ROUT outlier analysis."""

from __future__ import annotations

from app.stats.rout_models import RoutColumnResult, RoutParams


def _fmt(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.6g}"


def summarize_rout(params: RoutParams, columns: list[RoutColumnResult]) -> str:
    if not columns:
        return "No columns were found."
    paragraphs: list[str] = []
    for column in columns:
        if not column.available:
            paragraphs.append(
                f'"{column.title}" (n = {column.n}, {column.missing} missing, '
                f"{column.non_numeric} non-numeric): ROUT unavailable: "
                f"{column.note or 'insufficient data'}."
            )
            continue
        outliers = [point for point in column.points if point.is_outlier]
        if outliers:
            described = ", ".join(
                f"row {point.row_index + 1} (value {_fmt(point.value)})" for point in outliers
            )
            outlier_sentence = f"{len(outliers)} outlier(s) flagged at Q = {params.q}: {described}."
        else:
            outlier_sentence = f"No outliers flagged at Q = {params.q}."
        paragraphs.append(
            f'"{column.title}" (n = {column.n}, {column.missing} missing, '
            f"{column.non_numeric} non-numeric): ROUT robust center = "
            f"{_fmt(column.robust_center)}, RSDR = {_fmt(column.rsdr)}. "
            f"{outlier_sentence} After removing flagged points: n = {column.trimmed_n}, "
            f"mean = {_fmt(column.trimmed_mean)}, SD = {_fmt(column.trimmed_sd)}, "
            f"SEM = {_fmt(column.trimmed_sem)}."
        )
    return "\n\n".join(paragraphs)
