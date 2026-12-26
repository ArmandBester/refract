"""Plain-language summaries for Cox proportional-hazards regression."""

from __future__ import annotations

import math

from app.stats.cox_models import CoxResult


def _format_statistic(value: float | None) -> str:
    if value is None or not math.isfinite(value):
        return "not available"
    if value == 0.0:
        return "0"
    if abs(value) < 0.0001:
        return f"{value:.3e}"
    return f"{value:.6g}"


def _format_p_value(value: float | None) -> str:
    if value is None or not math.isfinite(value):
        return "not available"
    if value < 0.0001:
        return f"{value:.3e}"
    return f"{value:.4f}"


def build_cox_summary(result: CoxResult) -> str:
    if not result.available:
        return f"Cox regression is not available: {result.note}"
    alpha = result.params.alpha
    parts = [
        f"Cox proportional-hazards regression with {result.params.ties} ties was fit to "
        f"{result.n_subjects} subject(s) with {result.n_events} event(s) and "
        f"{len(result.predictors)} predictor(s)."
    ]
    overall = result.overall
    if overall.statistic is not None and overall.p_value is not None:
        decision = (
            "statistically significant"
            if overall.p_value <= alpha
            else "not statistically significant"
        )
        parts.append(
            f"The overall likelihood-ratio test is {decision} at alpha = {alpha} "
            f"(chi-square = {_format_statistic(overall.statistic)}, df = {overall.df}, "
            f"p = {_format_p_value(overall.p_value)})."
        )
    ph = result.ph_test
    if ph.available and ph.global_statistic is not None and ph.global_p_value is not None:
        decision = (
            "statistically significant"
            if ph.global_p_value <= alpha
            else "not statistically significant"
        )
        parts.append(
            f"The proportional-hazards test (global) is {decision} at alpha = {alpha} "
            f"(chi-square = {_format_statistic(ph.global_statistic)}, "
            f"df = {ph.global_df}, p = {_format_p_value(ph.global_p_value)})."
        )
    else:
        parts.append(f"The proportional-hazards test is not available: {ph.note}")
    if result.notes:
        parts.append(" ".join(result.notes))
    return " ".join(parts)


__all__ = ["build_cox_summary"]
