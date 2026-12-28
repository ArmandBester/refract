"""Survival table analysis: Kaplan-Meier curves and the log-rank test.

Tables use a time column, an event column (1 = event, 0 = censored), and an
optional group column. Open rows with a blank time or event are ignored, group
blanks fall back to one group named ``All``, and rows with time 0 are excluded
with a note. Kaplan-Meier curves, medians, and confidence intervals follow
``survival::survfit(..., conf.type = "log")``; the log-rank test follows
``survival::survdiff(..., rho = 0)``. Restricted mean survival time is
integrated up to the largest observed time across all groups.
"""

from __future__ import annotations

import math

import numpy as np
from scipy import stats

from app.stats.common import AssumptionCheck
from app.stats.stable_linear_algebra import svd_solve
from app.stats.survival_models import (
    KaplanMeierCurve,
    KaplanMeierPoint,
    LogRankGroup,
    LogRankResult,
    LogRankTrendResult,
    SurvivalColumn,
    SurvivalInput,
    SurvivalInputError,
    SurvivalParams,
    SurvivalResult,
    SurvivalRows,
)

_TOLERANCE = math.sqrt(float(np.finfo(float).eps))


def _group_index(columns: list[SurvivalColumn]) -> int | None:
    roles = [column.role for column in columns]
    valid_tail = all(role in {"group", "covariate"} for role in roles[2:])
    if (
        len(columns) < 2
        or roles[0] != "time"
        or roles[1] != "event"
        or not valid_tail
        or roles[2:].count("group") > 1
    ):
        raise SurvivalInputError(
            "The first column must be time, the second must be event, "
            "and later columns must be one optional group column and covariate columns."
        )
    return roles.index("group") if "group" in roles else None


def _cell_text(row: list[str | None], index: int) -> str:
    value = row[index] if index < len(row) else None
    return "" if value is None else value.strip()


def _parse_time(text: str, row_index: int) -> float:
    try:
        value = float(text)
    except ValueError as exc:
        raise SurvivalInputError(
            f"Time in row {row_index + 1} must be a non-negative number."
        ) from exc
    if not math.isfinite(value) or value < 0.0:
        raise SurvivalInputError(f"Time in row {row_index + 1} must be a non-negative number.")
    return value


def _parse_event(text: str, row_index: int) -> int:
    if text not in {"0", "1"}:
        raise SurvivalInputError(f"Event in row {row_index + 1} must be 0 (censored) or 1 (event).")
    return int(text)


def parse_survival_input(
    data: SurvivalInput,
) -> tuple[list[tuple[float, int, str]], int, int, int]:
    """Return used (time, event, group) rows and missing, zero-time, total row counts."""
    if data.kind != "survival":
        raise SurvivalInputError("Survival analysis is supported for Survival tables.")
    group_index = _group_index(data.columns)

    observations: list[tuple[float, int, str]] = []
    missing_rows = 0
    zero_time_rows = 0
    for row_index, row in enumerate(data.rows):
        time_text = _cell_text(row, 0)
        event_text = _cell_text(row, 1)
        if time_text == "" or event_text == "":
            missing_rows += 1
            continue
        time = _parse_time(time_text, row_index)
        event = _parse_event(event_text, row_index)
        group = _cell_text(row, group_index) if group_index is not None else ""
        if time == 0.0:
            zero_time_rows += 1
            continue
        observations.append((time, event, group or "All"))
    return observations, missing_rows, zero_time_rows, len(data.rows)


def _quantile_time(times: list[float], values: list[float | None]) -> float | None:
    """First time where a value reaches 0.5, averaging a flat exact-0.5 step."""
    candidates = [
        (time, value)
        for time, value in zip(times, values, strict=True)
        if value is not None and value < 0.5 + _TOLERANCE
    ]
    if not candidates:
        return None
    first_time, first_value = candidates[0]
    if abs(first_value - 0.5) < _TOLERANCE:
        below = [time for time, value in candidates if value < first_value]
        if below:
            return (first_time + below[0]) / 2.0
    return first_time


def _time_counts(
    observations: list[tuple[float, int]],
) -> tuple[dict[float, int], dict[float, int]]:
    events: dict[float, int] = {}
    censored: dict[float, int] = {}
    for time, event in observations:
        counts = events if event == 1 else censored
        counts[time] = counts.get(time, 0) + 1
    return events, censored


def _kaplan_meier(
    group: str,
    observations: list[tuple[float, int]],
    *,
    tau: float,
    confidence_level: float,
) -> KaplanMeierCurve:
    subjects = len(observations)
    event_counts, censored_counts = _time_counts(observations)
    events_total = sum(event_counts.values())
    times = sorted(set(event_counts) | set(censored_counts))
    z = float(stats.norm.ppf(1.0 - (1.0 - confidence_level) / 2.0))

    points: list[KaplanMeierPoint] = []
    survival = 1.0
    greenwood_sum = 0.0
    greenwood_infinite = False
    at_risk_count = subjects
    for time in times:
        n_at_risk = at_risk_count
        events = event_counts.get(time, 0)
        censored = censored_counts.get(time, 0)
        at_risk_count -= events + censored
        if events > 0:
            survival *= 1.0 - events / n_at_risk
            remaining = n_at_risk - events
            if remaining <= 0:
                greenwood_infinite = True
            else:
                greenwood_sum += events / (n_at_risk * remaining)
        if greenwood_infinite or survival <= 0.0:
            standard_error = None
            ci_lower = None
            ci_upper = None
        else:
            standard_error = survival * math.sqrt(greenwood_sum)
            if standard_error == 0.0:
                ci_lower = survival
                ci_upper = survival
            else:
                ratio = z * standard_error / survival
                ci_lower = survival * math.exp(-ratio)
                ci_upper = min(1.0, survival * math.exp(ratio))
        points.append(
            KaplanMeierPoint(
                time=time,
                n_at_risk=n_at_risk,
                events=events,
                censored=censored,
                survival=survival,
                standard_error=standard_error,
                ci_lower=ci_lower,
                ci_upper=ci_upper,
            )
        )

    point_times = [point.time for point in points]
    median = _quantile_time(point_times, [point.survival for point in points])
    median_ci_lower = _quantile_time(point_times, [point.ci_lower for point in points])
    median_ci_upper = _quantile_time(point_times, [point.ci_upper for point in points])

    rmst = 0.0
    previous_time = 0.0
    previous_survival = 1.0
    for point in points:
        rmst += previous_survival * (point.time - previous_time)
        previous_time = point.time
        previous_survival = point.survival
    rmst += previous_survival * (tau - previous_time)

    return KaplanMeierCurve(
        group=group,
        subjects=subjects,
        events=events_total,
        censored=subjects - events_total,
        median_survival=median,
        median_ci_lower=median_ci_lower,
        median_ci_upper=median_ci_upper,
        rmst=rmst,
        points=points,
    )


def _resolve_trend_scores(params: SurvivalParams, groups: list[str]) -> dict[str, float]:
    if params.trend_scores is None:
        return {group: float(index + 1) for index, group in enumerate(groups)}
    if set(params.trend_scores) != set(groups):
        raise SurvivalInputError("trend_scores must name every group in the table.")
    return {group: float(params.trend_scores[group]) for group in groups}


def _log_rank_arrays(
    curves: list[KaplanMeierCurve],
    grouped: list[tuple[str, list[tuple[float, int]]]],
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    num_groups = len(curves)
    counts = [_time_counts(rows) for _group, rows in grouped]
    at_risk = [len(rows) for _group, rows in grouped]
    observed = np.zeros(num_groups, dtype=float)
    expected = np.zeros(num_groups, dtype=float)
    variance = np.zeros((num_groups, num_groups), dtype=float)
    times = sorted({time for _group, rows in grouped for time, _event in rows})
    for time in times:
        events = [event_counts.get(time, 0) for event_counts, _ in counts]
        risk_now = at_risk[:]
        for index, (event_counts, censored_counts) in enumerate(counts):
            at_risk[index] -= event_counts.get(time, 0) + censored_counts.get(time, 0)
        total_events_at_time = sum(events)
        if total_events_at_time == 0:
            continue
        total_at_risk = sum(risk_now)
        proportions = np.asarray(risk_now, dtype=float) / total_at_risk
        observed += np.asarray(events, dtype=float)
        expected += total_events_at_time * proportions
        if total_at_risk > 1:
            factor = (
                total_events_at_time * (total_at_risk - total_events_at_time) / (total_at_risk - 1)
            )
            variance += factor * (np.diag(proportions) - np.outer(proportions, proportions))
    return observed, expected, variance


def _log_rank(
    curves: list[KaplanMeierCurve],
    grouped: list[tuple[str, list[tuple[float, int]]]],
    trend_scores: dict[str, float],
) -> tuple[LogRankResult, LogRankTrendResult]:
    def unavailable(note: str) -> LogRankResult:
        return LogRankResult(available=False, note=note)

    def trend_unavailable(note: str) -> LogRankTrendResult:
        return LogRankTrendResult(available=False, scores=trend_scores, note=note)

    def trend_failure() -> LogRankTrendResult:
        return trend_unavailable("The log-rank trend test could not be computed for these data.")

    if len(curves) < 2:
        note = "The log-rank test needs at least two groups."
        trend_note = "The log-rank trend test needs at least two groups."
        return unavailable(note), trend_unavailable(trend_note)
    if sum(curve.events for curve in curves) == 0:
        note = "The log-rank test needs at least one event."
        trend_note = "The log-rank trend test needs at least one event."
        return unavailable(note), trend_unavailable(trend_note)

    num_groups = len(curves)
    observed, expected, variance = _log_rank_arrays(curves, grouped)
    diff = (observed - expected)[:-1]
    covariance = variance[:-1, :-1]
    log_rank: LogRankResult
    solved = svd_solve(covariance, diff)
    if solved is None:
        log_rank = unavailable("The log-rank test could not be computed for these data.")
    else:
        statistic = float(diff @ solved)
        df = num_groups - 1
        if not math.isfinite(statistic) or statistic < 0.0:
            log_rank = unavailable("The log-rank test could not be computed for these data.")
        else:
            p_value = float(stats.chi2.sf(statistic, df))
            log_rank = LogRankResult(
                available=True,
                statistic=statistic,
                df=df,
                p_value=p_value if math.isfinite(p_value) else None,
                groups=[
                    LogRankGroup(
                        group=curve.group,
                        subjects=curve.subjects,
                        events=curve.events,
                        expected_events=float(expected[index]),
                    )
                    for index, curve in enumerate(curves)
                ],
            )

    if len(set(trend_scores.values())) <= 1:
        return log_rank, trend_unavailable(
            "The log-rank trend test needs scores that are not all equal."
        )
    score_vector = np.asarray([trend_scores[curve.group] for curve in curves], dtype=float)
    numerator = float(score_vector @ (observed - expected))
    denominator = float(score_vector @ variance @ score_vector)
    if not math.isfinite(numerator) or not math.isfinite(denominator) or denominator <= 0.0:
        return log_rank, trend_failure()
    trend_statistic = numerator * numerator / denominator
    if not math.isfinite(trend_statistic):
        return log_rank, trend_failure()
    trend_p = float(stats.chi2.sf(trend_statistic, 1))
    return log_rank, LogRankTrendResult(
        available=True,
        statistic=trend_statistic,
        df=1,
        p_value=trend_p if math.isfinite(trend_p) else None,
        scores=trend_scores,
    )


def _build_checks(result: SurvivalResult) -> list[AssumptionCheck]:
    checks = [
        AssumptionCheck(
            name="Numeric data",
            status="passed",
            detail="Time values are non-negative numbers and event values are 0 or 1.",
        )
    ]
    if result.rows.missing_rows > 0:
        checks.append(
            AssumptionCheck(
                name="Complete observations",
                status="warning",
                detail=(
                    f"{result.rows.missing_rows} row(s) with a missing time or event were ignored."
                ),
            )
        )
    else:
        checks.append(
            AssumptionCheck(
                name="Complete observations",
                status="passed",
                detail="Every row has a time and an event indicator.",
            )
        )
    if result.rows.events == 0:
        checks.append(
            AssumptionCheck(
                name="Events observed",
                status="warning",
                detail="No events were observed; medians and the log-rank tests are unavailable.",
            )
        )
    else:
        checks.append(
            AssumptionCheck(
                name="Events observed",
                status="passed",
                detail=f"{result.rows.events} event(s) were observed.",
            )
        )
    if len(result.curves) >= 2:
        checks.append(
            AssumptionCheck(
                name="Groups",
                status="passed",
                detail=f"The log-rank test compares {len(result.curves)} groups.",
            )
        )
    else:
        checks.append(
            AssumptionCheck(
                name="Groups",
                status="not_applicable",
                detail="Only one group is present; the log-rank test is not applicable.",
            )
        )
    checks.append(
        AssumptionCheck(
            name="Independent subjects",
            status="not_applicable",
            detail=(
                "Rows must be independent subjects; censoring must be unrelated "
                "to the event time. These cannot be verified automatically."
            ),
        )
    )
    return checks


def format_statistic(value: float | None) -> str:
    if value is None or not math.isfinite(value):
        return "not available"
    if value == 0.0:
        return "0"
    if abs(value) < 0.0001:
        return f"{value:.3e}"
    return f"{value:.6g}"


def format_p_value(value: float | None) -> str:
    if value is None or not math.isfinite(value):
        return "not available"
    if value < 0.0001:
        return f"{value:.3e}"
    return f"{value:.4f}"


def _build_summary(result: SurvivalResult) -> str:
    if result.rows.subjects == 0:
        return (
            "Survival analysis is not available: no rows with a positive time "
            "and an event indicator were found."
        )
    parts = [
        f"Kaplan-Meier curves were fit to {result.rows.subjects} subject(s) "
        f"across {result.rows.groups} group(s)."
    ]
    medians = ", ".join(
        f"{curve.group} = {format_statistic(curve.median_survival)}"
        if curve.median_survival is not None
        else f"{curve.group} not reached"
        for curve in result.curves
    )
    parts.append(f"The median survival for each group is: {medians}.")
    alpha = result.params.alpha
    log_rank = result.log_rank
    if log_rank.available and log_rank.statistic is not None and log_rank.p_value is not None:
        decision = (
            "statistically significant"
            if log_rank.p_value <= alpha
            else "not statistically significant"
        )
        parts.append(
            f"The log-rank test for a difference between groups is {decision} at "
            f"alpha = {alpha} (chi-square = {format_statistic(log_rank.statistic)}, "
            f"df = {log_rank.df}, p = {format_p_value(log_rank.p_value)})."
        )
    else:
        parts.append(f"The log-rank test is not available: {log_rank.note}")
    trend = result.log_rank_trend
    if trend.available and trend.statistic is not None and trend.p_value is not None:
        decision = (
            "statistically significant"
            if trend.p_value <= alpha
            else "not statistically significant"
        )
        parts.append(
            f"The log-rank trend test across group scores is {decision} at "
            f"alpha = {alpha} (chi-square = {format_statistic(trend.statistic)}, "
            f"df = {trend.df}, p = {format_p_value(trend.p_value)})."
        )
    else:
        parts.append(f"The log-rank trend test is not available: {trend.note}")
    if result.notes:
        parts.append(" ".join(result.notes))
    return " ".join(parts)


def compute_survival(data: SurvivalInput, params: SurvivalParams) -> SurvivalResult:
    """Run Kaplan-Meier curves and the log-rank test on a table snapshot."""
    observations, missing_rows, zero_time_rows, total_rows = parse_survival_input(data)

    notes: list[str] = []
    if zero_time_rows > 0:
        notes.append(
            f"{zero_time_rows} row(s) with time 0 were excluded from the survival analysis."
        )
    if missing_rows > 0:
        notes.append(f"{missing_rows} row(s) with a missing time or event were ignored.")

    grouped: list[tuple[str, list[tuple[float, int]]]] = []
    by_group: dict[str, list[tuple[float, int]]] = {}
    for time, event, group in observations:
        if group not in by_group:
            by_group[group] = []
            grouped.append((group, by_group[group]))
        by_group[group].append((time, event))

    trend_scores = _resolve_trend_scores(params, [group for group, _rows in grouped])
    tau = max((time for time, _event, _group in observations), default=0.0)
    curves = [
        _kaplan_meier(
            group,
            rows,
            tau=tau,
            confidence_level=params.confidence_level,
        )
        for group, rows in grouped
    ]
    log_rank, log_rank_trend = _log_rank(curves, grouped, trend_scores)

    events = sum(curve.events for curve in curves)
    result = SurvivalResult(
        table_id=data.table_id,
        table_name=data.table_name,
        kind=data.kind,
        params=params,
        rows=SurvivalRows(
            total_rows=total_rows,
            subjects=len(observations),
            groups=len(curves),
            events=events,
            censored=len(observations) - events,
            missing_rows=missing_rows,
            zero_time_rows=zero_time_rows,
        ),
        curves=curves,
        log_rank=log_rank,
        log_rank_trend=log_rank_trend,
        notes=notes,
        checks=[],
        summary="",
    )
    result.checks = _build_checks(result)
    result.summary = _build_summary(result)
    return result


__all__ = [
    "SurvivalColumn",
    "SurvivalInput",
    "SurvivalInputError",
    "SurvivalParams",
    "SurvivalResult",
    "format_p_value",
    "format_statistic",
    "compute_survival",
    "parse_survival_input",
]
