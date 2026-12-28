from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

import pytest

from app.stats.survival import (
    SurvivalColumn,
    SurvivalInput,
    SurvivalParams,
    compute_survival,
)

GOLDEN_DIR = Path(__file__).parent / "survival"


def _assert_close(actual: float | None, expected: float | None, *, label: str) -> None:
    if expected is None:
        assert actual is None, f"{label}: expected None, got {actual!r}"
        return
    assert actual is not None, f"{label}: expected {expected!r}, got None"
    assert actual == pytest.approx(expected, rel=1e-7, abs=1e-9), (
        f"{label}: expected {expected!r}, got {actual!r}"
    )


def _load_table(file_name: str) -> tuple[list[str], list[list[str | None]]]:
    with (GOLDEN_DIR / file_name).open(newline="", encoding="utf-8") as handle:
        rows = list(csv.reader(handle))
    header = rows[0]
    body: list[list[str | None]] = []
    for row in rows[1:]:
        body.append([cell if cell != "" else None for cell in row])
    return header, body


def _input(file_name: str) -> SurvivalInput:
    header, rows = _load_table(file_name)
    roles = ["time", "event", "group"]
    columns = [SurvivalColumn(title=title, role=roles[index]) for index, title in enumerate(header)]
    return SurvivalInput(
        table_id=90,
        table_name="Survival golden data",
        kind="survival",
        columns=columns,
        rows=rows,
    )


def test_survival_golden_against_r() -> None:
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    assert len(expected["cases"]) >= 13

    for case in expected["cases"]:
        params = SurvivalParams(**case["params"])
        result = compute_survival(_input(case["input_file"]), params)
        label = case["name"]

        assert result.table_id == 90
        assert result.table_name == "Survival golden data"
        assert result.kind == "survival"
        assert result.params == params
        assert result.rows.zero_time_rows == case["zero_time_rows"], f"{label}: zero time rows"
        assert result.rows.missing_rows == case["dropped_rows"], f"{label}: dropped rows"
        assert len(result.curves) == len(case["curves"]), f"{label}: curve count"
        json.dumps(result.model_dump(), allow_nan=False)

        expected_curves = {curve["group"]: curve for curve in case["curves"]}
        assert {curve.group for curve in result.curves} == set(expected_curves), (
            f"{label}: group names"
        )
        for curve in result.curves:
            want = expected_curves[curve.group]
            prefix = f"{label}.{curve.group}"
            assert curve.subjects == want["subjects"], f"{prefix}: subjects"
            assert curve.events == want["events"], f"{prefix}: events"
            assert curve.censored == want["censored"], f"{prefix}: censored"
            _assert_close(curve.median_survival, want["median_survival"], label=f"{prefix}.median")
            _assert_close(
                curve.median_ci_lower, want["median_ci_lower"], label=f"{prefix}.median_lcl"
            )
            _assert_close(
                curve.median_ci_upper, want["median_ci_upper"], label=f"{prefix}.median_ucl"
            )
            _assert_close(curve.rmst, want["rmst"], label=f"{prefix}.rmst")
            assert len(curve.points) == len(want["points"]), f"{prefix}: point count"
            for point, want_point in zip(curve.points, want["points"], strict=True):
                point_prefix = f"{prefix}.t={point.time}"
                _assert_close(point.time, want_point["time"], label=f"{point_prefix}.time")
                assert point.n_at_risk == want_point["n_at_risk"], f"{point_prefix}: n_at_risk"
                assert point.events == want_point["events"], f"{point_prefix}: events"
                assert point.censored == want_point["censored"], f"{point_prefix}: censored"
                _assert_close(
                    point.survival, want_point["survival"], label=f"{point_prefix}.survival"
                )
                _assert_close(
                    point.standard_error,
                    want_point["standard_error"],
                    label=f"{point_prefix}.se",
                )
                _assert_close(point.ci_lower, want_point["ci_lower"], label=f"{point_prefix}.lcl")
                _assert_close(point.ci_upper, want_point["ci_upper"], label=f"{point_prefix}.ucl")

        want_lr = case["log_rank"]
        lr = result.log_rank
        assert lr.available is want_lr["available"], f"{label}: log-rank availability"
        if want_lr["available"]:
            _assert_close(lr.statistic, want_lr["statistic"], label=f"{label}.lr.stat")
            assert lr.df == want_lr["df"], f"{label}: log-rank df"
            _assert_close(lr.p_value, want_lr["p_value"], label=f"{label}.lr.p")
            assert lr.note is None
            expected_groups: dict[str, Any] = {g["group"]: g for g in want_lr["groups"]}
            assert {g.group for g in lr.groups} == set(expected_groups)
            for group in lr.groups:
                want_group = expected_groups[group.group]
                assert group.subjects == want_group["subjects"], f"{label}.{group.group}: subjects"
                assert group.events == want_group["events"], f"{label}.{group.group}: events"
                _assert_close(
                    group.expected_events,
                    want_group["expected_events"],
                    label=f"{label}.{group.group}.expected",
                )
        else:
            assert lr.statistic is None
            assert lr.df is None
            assert lr.p_value is None
            assert lr.groups == []
            assert lr.note

        want_trend = case["log_rank_trend"]
        trend = result.log_rank_trend
        assert trend.available is want_trend["available"], f"{label}: trend availability"
        assert set(trend.scores) == set(want_trend["scores"]), f"{label}: trend score groups"
        for group, score in want_trend["scores"].items():
            _assert_close(trend.scores[group], score, label=f"{label}.{group}.score")
        if want_trend["available"]:
            _assert_close(trend.statistic, want_trend["statistic"], label=f"{label}.trend.stat")
            assert trend.df == want_trend["df"], f"{label}: trend df"
            _assert_close(trend.p_value, want_trend["p_value"], label=f"{label}.trend.p")
            assert trend.note is None
        else:
            assert trend.statistic is None
            assert trend.df is None
            assert trend.p_value is None
            assert trend.note == want_trend["note"]

        assert result.checks, f"{label}: checks missing"
        assert all(check.detail for check in result.checks)
        assert result.summary, f"{label}: summary missing"
        if case["zero_time_rows"] > 0:
            assert any("time 0" in note for note in result.notes), f"{label}: zero-time note"
