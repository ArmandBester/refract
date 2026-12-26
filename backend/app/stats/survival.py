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
from app.stats.survival_models import (
    KaplanMeierCurve,
    KaplanMeierPoint,
    LogRankGroup,
    LogRankResult,
    SurvivalColumn,
    SurvivalInput,
    SurvivalInputError,
    SurvivalParams,
    SurvivalResult,
    SurvivalRows,
)

_TOLERANCE = math.sqrt(float(np.finfo(float).eps))


def _parse_columns(columns: list[SurvivalColumn]) -> tuple[int, int, int | None]:
    roles = [column.role for column in columns]
    valid = len(columns) in (2, 3) and roles[0] == "time" and roles[1] == "event"
    if valid and len(columns) == 3 and roles[2] != "group":
        valid = False
    if not valid:
        raise SurvivalInputError(
            "The first column must be time, the second must be event, "
            "and the optional third column must be group."
        )
    return 0, 1, 2 if len(columns) == 3 else None


def _parse_time(raw: str | None, row_index: int) -> float:
    text = "" if raw is None else raw.strip()
    try:
        value = float(text)
    except ValueError as exc:
        raise SurvivalInputError(
            f"Time in row {row_index + 1} must be a non-negative number."
        ) from exc
    if not math.isfinite(value) or value < 0.0:
        raise SurvivalInputError(f"Time in row {row_index + 1} must be a non-negative number.")
    return value


def _parse_event(raw: str | None, row_index: int) -> int:
    text = "" if raw is None else raw.strip()
    if text not in {"0", "1"}:
        raise SurvivalInputError(f"Event in row {row_index + 1} must be 0 (censored) or 1 (event).")
    return int(text)


def parse_survival_input(
    data: SurvivalInput,
) -> tuple[list[tuple[float, int, str]], int, int, int]:
    """Return used (time, event, group) rows and missing, zero-time, total row counts."""
    if data.kind != "survival":
        raise SurvivalInputError("Survival analysis is supported for Survival tables.")
    time_index, event_index, group_index = _parse_columns(data.columns)

    observations: list[tuple[float, int, str]] = []
    missing_rows = 0
    zero_time_rows = 0
    for row_index, row in enumerate(data.rows):
        time_raw = row[time_index] if time_index < len(row) else None
        event_raw = row[event_index] if event_index < len(row) else None
        time_text = "" if time_raw is None else time_raw.strip()
        event_text = "" if event_raw is None else event_raw.strip()
        if time_text == "" or event_text == "":
            missing_rows += 1
            continue
        time = _parse_time(time_raw, row_index)
        event = _parse_event(event_raw, row_index)
        group = "All"
        if group_index is not None:
            group_raw = row[group_index] if group_index < len(row) else None
            if group_raw is not None and group_raw.strip() != "":
                group = group_raw.strip()
        if time == 0.0:
            zero_time_rows += 1
            continue
        observations.append((time, event, group))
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


def _kaplan_meier(
    group: str,
    observations: list[tuple[float, int]],
    *,
    tau: float,
    confidence_level: float,
) -> KaplanMeierCurve:
    subjects = len(observations)
    events_total = sum(event for _time, event in observations)
    times = sorted({time for time, _event in observations})
    z = float(stats.norm.ppf(1.0 - (1.0 - confidence_level) / 2.0))

    points: list[KaplanMeierPoint] = []
    survival = 1.0
    greenwood_sum = 0.0
    greenwood_infinite = False
    for time in times:
        n_at_risk = sum(1 for observed_time, _event in observations if observed_time >= time)
        events = sum(
            1 for observed_time, event in observations if observed_time == time and event == 1
        )
        censored = sum(
            1 for observed_time, event in observations if observed_time == time and event == 0
        )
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


def _log_rank(
    curves: list[KaplanMeierCurve],
    grouped: list[tuple[str, list[tuple[float, int]]]],
) -> LogRankResult:
    if len(curves) < 2:
        return LogRankResult(available=False, note="The log-rank test needs at least two groups.")
    total_events = sum(curve.events for curve in curves)
    if total_events == 0:
        return LogRankResult(available=False, note="The log-rank test needs at least one event.")

    num_groups = len(curves)
    observed = np.zeros(num_groups, dtype=float)
    expected = np.zeros(num_groups, dtype=float)
    variance = np.zeros((num_groups, num_groups), dtype=float)
    event_times = sorted({time for _group, rows in grouped for time, event in rows if event == 1})
    for time in event_times:
        at_risk = [
            sum(1 for observed_time, _event in rows if observed_time >= time)
            for _group, rows in grouped
        ]
        events = [
            sum(1 for observed_time, event in rows if observed_time == time and event == 1)
            for _group, rows in grouped
        ]
        total_at_risk = sum(at_risk)
        total_events_at_time = sum(events)
        if total_at_risk == 0 or total_events_at_time == 0:
            continue
        proportions = np.asarray(at_risk, dtype=float) / total_at_risk
        observed += np.asarray(events, dtype=float)
        expected += total_events_at_time * proportions
        if total_at_risk > 1:
            factor = (
                total_events_at_time * (total_at_risk - total_events_at_time) / (total_at_risk - 1)
            )
            variance += factor * (np.diag(proportions) - np.outer(proportions, proportions))

    def unavailable(note: str) -> LogRankResult:
        return LogRankResult(available=False, note=note)

    diff = (observed - expected)[:-1]
    covariance = variance[:-1, :-1]
    try:
        solved = np.linalg.solve(covariance, diff)
    except np.linalg.LinAlgError:
        return unavailable("The log-rank test could not be computed for these data.")
    statistic = float(diff @ solved)
    df = num_groups - 1
    if not math.isfinite(statistic) or statistic < 0.0:
        return unavailable("The log-rank test could not be computed for these data.")
    p_value = float(stats.chi2.sf(statistic, df))
    return LogRankResult(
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
                detail="No events were observed; medians and the log-rank test are unavailable.",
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
        f"{curve.group} = {_format_statistic(curve.median_survival)}"
        if curve.median_survival is not None
        else f"{curve.group} not reached"
        for curve in result.curves
    )
    parts.append(f"The median survival for each group is: {medians}.")
    log_rank = result.log_rank
    if log_rank.available and log_rank.statistic is not None and log_rank.p_value is not None:
        alpha = result.params.alpha
        decision = (
            "statistically significant"
            if log_rank.p_value <= alpha
            else "not statistically significant"
        )
        parts.append(
            f"The log-rank test for a difference between groups is {decision} at "
            f"alpha = {alpha} (chi-square = {_format_statistic(log_rank.statistic)}, "
            f"df = {log_rank.df}, p = {_format_p_value(log_rank.p_value)})."
        )
    else:
        parts.append(f"The log-rank test is not available: {log_rank.note}")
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
    log_rank = _log_rank(curves, grouped)

    events = sum(1 for _time, event, _group in observations if event == 1)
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
    "compute_survival",
    "parse_survival_input",
]
