from __future__ import annotations

import json
import math

import pytest

from app.stats.survival import (
    SurvivalColumn,
    SurvivalInput,
    SurvivalInputError,
    SurvivalParams,
    compute_survival,
)


def _input(
    rows: list[list[str | None]],
    *,
    kind: str = "survival",
    columns: list[SurvivalColumn] | None = None,
) -> SurvivalInput:
    return SurvivalInput(
        table_id=7,
        table_name="Times",
        kind=kind,
        columns=columns
        if columns is not None
        else [
            SurvivalColumn(title="Time", role="time"),
            SurvivalColumn(title="Event", role="event"),
            SurvivalColumn(title="Group", role="group"),
        ],
        rows=rows,
    )


def test_survival_known_curve_values() -> None:
    result = compute_survival(
        _input([["1", "1", "A"], ["2", "1", "A"], ["3", "1", "A"]]),
        SurvivalParams(),
    )
    curve = result.curves[0]
    assert curve.group == "A"
    assert curve.subjects == 3
    assert curve.events == 3
    assert curve.censored == 0
    assert [point.time for point in curve.points] == [1.0, 2.0, 3.0]
    assert [point.survival for point in curve.points] == pytest.approx([2 / 3, 1 / 3, 0.0])
    assert curve.points[0].standard_error == pytest.approx(0.2721655269759087)
    assert curve.points[0].ci_lower == pytest.approx(0.2995071303590223)
    assert curve.points[0].ci_upper == 1.0
    assert curve.points[2].standard_error is None
    assert curve.points[2].ci_lower is None
    assert curve.median_survival == 2.0
    assert curve.median_ci_lower == 1.0
    assert curve.median_ci_upper is None
    assert curve.rmst == pytest.approx(2.0)
    assert result.log_rank.available is False
    assert "two groups" in (result.log_rank.note or "")
    assert "median survival" in result.summary


def test_survival_median_at_exactly_half_uses_next_lower_time() -> None:
    rows = [
        ["2", "0", "B"],
        ["3", "0", "B"],
        ["4", "0", "B"],
        ["5", "0", "B"],
        ["6", "1", "B"],
        ["7", "1", "B"],
    ]
    result = compute_survival(_input(rows), SurvivalParams())
    curve = result.curves[0]
    assert curve.points[4].survival == pytest.approx(0.5)
    assert curve.median_survival == 6.5
    assert curve.median_ci_lower == 6.0
    assert curve.median_ci_upper is None


def test_survival_zero_time_and_blank_rows_are_noted_and_dropped() -> None:
    result = compute_survival(
        _input(
            [
                ["0", "1", "A"],
                ["1", "1", "A"],
                ["", "", "A"],
                [None, "1", "A"],
                ["", "0", "A"],
                ["2", "1", "A"],
            ]
        ),
        SurvivalParams(),
    )
    assert result.rows.total_rows == 6
    assert result.rows.zero_time_rows == 1
    assert result.rows.missing_rows == 3
    assert result.rows.subjects == 2
    assert result.rows.events == 2
    assert result.curves[0].subjects == 2
    assert any("time 0" in note for note in result.notes)
    assert any("missing" in note for note in result.notes)


def test_survival_blank_group_becomes_all() -> None:
    result = compute_survival(
        _input([["1", "1", ""], ["2", "1", "   "], ["3", "0", "Treated"], ["4", "1", "Treated"]]),
        SurvivalParams(),
    )
    assert [curve.group for curve in result.curves] == ["All", "Treated"]
    assert result.curves[0].subjects == 2
    assert result.curves[1].subjects == 2
    assert result.log_rank.available is True


def test_survival_two_groups_log_rank_and_confidence_level() -> None:
    rows = [
        ["1", "1", "A"],
        ["2", "0", "A"],
        ["2", "1", "A"],
        ["3", "1", "A"],
        ["4", "0", "A"],
        ["5", "1", "B"],
        ["6", "1", "B"],
        ["6", "0", "B"],
        ["7", "1", "B"],
        ["8", "0", "B"],
    ]
    result = compute_survival(_input(rows), SurvivalParams())
    log_rank = result.log_rank
    assert log_rank.available is True
    assert log_rank.statistic == pytest.approx(4.468415850480725)
    assert log_rank.df == 1
    assert log_rank.p_value == pytest.approx(0.034526989055866056)
    assert [group.group for group in log_rank.groups] == ["A", "B"]
    assert log_rank.groups[0].expected_events == pytest.approx(1.2301587301587302)
    assert result.curves[0].median_survival == 3.0
    assert result.curves[1].median_survival == 7.0
    assert result.curves[0].rmst == pytest.approx(3.9)
    assert result.curves[1].rmst == pytest.approx(6.7)

    strict = compute_survival(
        _input(rows),
        SurvivalParams(alpha=0.01, confidence_level=0.9),
    )
    assert strict.params.alpha == 0.01
    assert strict.params.confidence_level == 0.9
    assert strict.log_rank.statistic == pytest.approx(log_rank.statistic)
    assert strict.curves[0].points[0].ci_lower != pytest.approx(result.curves[0].points[0].ci_lower)
    assert "alpha = 0.01" in strict.summary


def test_survival_log_rank_is_invariant_to_group_order_and_time_scale() -> None:
    base_rows = [
        ["1", "1", "A"],
        ["2", "0", "A"],
        ["3", "1", "A"],
        ["2", "1", "B"],
        ["4", "1", "B"],
        ["5", "0", "B"],
    ]
    base = compute_survival(_input(base_rows), SurvivalParams())
    swapped = compute_survival(
        _input([row[:2] + ["B" if row[2] == "A" else "A"] for row in base_rows]),
        SurvivalParams(),
    )
    scaled = compute_survival(
        _input([[str(float(row[0]) * 10.0), row[1], row[2]] for row in base_rows]),
        SurvivalParams(),
    )
    assert swapped.log_rank.available is True
    assert swapped.log_rank.statistic == pytest.approx(base.log_rank.statistic)
    assert scaled.log_rank.statistic == pytest.approx(base.log_rank.statistic)
    assert scaled.log_rank.p_value == pytest.approx(base.log_rank.p_value)
    assert scaled.curves[0].median_survival == pytest.approx(
        (base.curves[0].median_survival or 0.0) * 10.0
    )


def test_survival_one_group_or_no_events_make_log_rank_unavailable() -> None:
    one_group = compute_survival(
        _input([["1", "1", "A"], ["2", "1", "A"], ["3", "0", "A"]]),
        SurvivalParams(),
    )
    assert len(one_group.curves) == 1
    assert one_group.log_rank.available is False
    assert "two groups" in (one_group.log_rank.note or "")
    assert "not available" in one_group.summary

    no_events = compute_survival(
        _input([["1", "0", "A"], ["2", "0", "A"], ["2", "0", "B"], ["3", "0", "B"]]),
        SurvivalParams(),
    )
    assert no_events.log_rank.available is False
    assert "at least one event" in (no_events.log_rank.note or "")
    for curve in no_events.curves:
        assert curve.events == 0
        assert curve.median_survival is None
        assert curve.rmst == pytest.approx(3.0)
    events_check = next(check for check in no_events.checks if check.name == "Events observed")
    assert events_check.status == "warning"


def test_survival_empty_input_is_unavailable() -> None:
    result = compute_survival(_input([["", "", ""], ["0", "1", "A"]]), SurvivalParams())
    assert result.curves == []
    assert result.rows.subjects == 0
    assert result.rows.zero_time_rows == 1
    assert result.log_rank.available is False
    assert result.log_rank.note
    assert "not available" in result.summary
    json.dumps(result.model_dump(), allow_nan=False)


def test_survival_input_structure_and_value_errors() -> None:
    with pytest.raises(SurvivalInputError, match="Survival tables"):
        compute_survival(_input([["1", "1", "A"]], kind="column"), SurvivalParams())
    for columns in (
        [
            SurvivalColumn(title="Event", role="event"),
            SurvivalColumn(title="Time", role="time"),
        ],
        [
            SurvivalColumn(title="Time", role="time"),
            SurvivalColumn(title="Group", role="group"),
        ],
        [
            SurvivalColumn(title="Time", role="time"),
            SurvivalColumn(title="Event", role="event"),
            SurvivalColumn(title="Extra", role="value"),
        ],
    ):
        with pytest.raises(SurvivalInputError, match="first column must be time"):
            compute_survival(_input([["1", "1", "A"]], columns=columns), SurvivalParams())
    for time_text in ("-1", "abc", "nan", "inf"):
        with pytest.raises(SurvivalInputError, match="non-negative number"):
            compute_survival(_input([[time_text, "1", "A"]]), SurvivalParams())
    for event_text in ("2", "-1", "yes", "1.5"):
        with pytest.raises(SurvivalInputError, match="0 \\(censored\\) or 1 \\(event\\)"):
            compute_survival(_input([["1", event_text, "A"]]), SurvivalParams())


def test_survival_trend_default_scores_equal_log_rank_for_two_groups() -> None:
    rows = [
        ["1", "1", "A"],
        ["2", "0", "A"],
        ["2", "1", "A"],
        ["3", "1", "A"],
        ["4", "0", "A"],
        ["5", "1", "B"],
        ["6", "1", "B"],
        ["6", "0", "B"],
        ["7", "1", "B"],
        ["8", "0", "B"],
    ]
    result = compute_survival(_input(rows), SurvivalParams())
    trend = result.log_rank_trend
    assert trend.available is True
    assert trend.scores == {"A": 1.0, "B": 2.0}
    assert trend.df == 1
    assert trend.statistic == pytest.approx(result.log_rank.statistic or 0.0)
    assert trend.p_value == pytest.approx(result.log_rank.p_value or 0.0)
    assert "trend" in result.summary


def test_survival_trend_scores_shift_scale_invariance_and_custom_effect() -> None:
    rows = [
        ["1", "1", "Control"],
        ["2", "1", "Control"],
        ["3", "0", "Control"],
        ["4", "0", "Control"],
        ["1", "1", "Low"],
        ["2", "0", "Low"],
        ["3", "1", "Low"],
        ["5", "1", "Low"],
        ["2", "1", "High"],
        ["3", "1", "High"],
        ["4", "1", "High"],
        ["6", "0", "High"],
    ]
    base = compute_survival(
        _input(rows),
        SurvivalParams(trend_scores={"Control": 0.0, "Low": 1.0, "High": 3.0}),
    )
    shifted = compute_survival(
        _input(rows),
        SurvivalParams(trend_scores={"Control": 10.0, "Low": 12.0, "High": 16.0}),
    )
    reversed_scores = compute_survival(
        _input(rows),
        SurvivalParams(trend_scores={"Control": 0.0, "Low": -1.0, "High": -3.0}),
    )
    default = compute_survival(_input(rows), SurvivalParams())
    assert base.log_rank_trend.available is True
    assert base.log_rank_trend.scores == {"Control": 0.0, "Low": 1.0, "High": 3.0}
    assert base.log_rank_trend.statistic == pytest.approx(shifted.log_rank_trend.statistic or 0.0)
    assert base.log_rank_trend.statistic == pytest.approx(
        reversed_scores.log_rank_trend.statistic or 0.0
    )
    assert base.log_rank_trend.statistic != pytest.approx(default.log_rank_trend.statistic or 0.0)


def test_survival_trend_unavailable_cases_and_score_errors() -> None:
    three_groups = [
        ["1", "1", "A"],
        ["2", "1", "B"],
        ["3", "1", "C"],
    ]
    equal = compute_survival(
        _input(three_groups),
        SurvivalParams(trend_scores={"A": 1.0, "B": 1.0, "C": 1.0}),
    )
    assert equal.log_rank_trend.available is False
    assert equal.log_rank_trend.scores == {"A": 1.0, "B": 1.0, "C": 1.0}
    assert "not all equal" in (equal.log_rank_trend.note or "")

    one_group = compute_survival(_input([["1", "1", "A"], ["2", "0", "A"]]), SurvivalParams())
    assert one_group.log_rank_trend.available is False
    assert "two groups" in (one_group.log_rank_trend.note or "")
    assert one_group.log_rank_trend.scores == {"A": 1.0}

    no_events = compute_survival(
        _input([["1", "0", "A"], ["2", "0", "B"]]),
        SurvivalParams(),
    )
    assert no_events.log_rank_trend.available is False
    assert "at least one event" in (no_events.log_rank_trend.note or "")

    for scores in ({"A": 1.0}, {"A": 1.0, "B": 2.0, "C": 3.0}):
        with pytest.raises(SurvivalInputError, match="trend_scores"):
            compute_survival(
                _input([["1", "1", "A"], ["2", "1", "B"]]), SurvivalParams(trend_scores=scores)
            )
    with pytest.raises(ValueError, match="finite"):
        SurvivalParams(trend_scores={"A": float("nan")})


def test_survival_near_collinear_log_rank_keeps_finite_statistic() -> None:
    rows: list[list[str | None]] = [["1", "1", "A"]]
    remaining_a = 99
    remaining_b = 100
    time = 1
    while remaining_a + remaining_b > 0:
        time += 1
        deaths_a = min(max(1, remaining_a // 2), remaining_a) if remaining_a > 0 else 0
        deaths_b = min(max(1, remaining_b // 2), remaining_b) if remaining_b > 0 else 0
        rows.extend([str(time), "1", "A"] for _ in range(deaths_a))
        rows.extend([str(time), "1", "B"] for _ in range(deaths_b))
        remaining_a -= deaths_a
        remaining_b -= deaths_b
    rows.append(["1.5", "0", "C"])
    result = compute_survival(_input(rows), SurvivalParams())
    log_rank = result.log_rank
    assert log_rank.available is True
    assert log_rank.df == 2
    assert log_rank.statistic is not None
    assert log_rank.statistic == pytest.approx(0.0074025641785420374)
    assert log_rank.p_value is not None and math.isfinite(log_rank.p_value)
    json.dumps(result.model_dump(), allow_nan=False)


def test_survival_params_validation_and_json_safety() -> None:
    for kwargs in (
        {"alpha": 0.0},
        {"alpha": 1.0},
        {"confidence_level": 0.0},
        {"confidence_level": 1.0},
    ):
        with pytest.raises(ValueError):
            SurvivalParams(**kwargs)

    result = compute_survival(
        _input([["1e-200", "1", "A"], ["2e-200", "1", "B"], ["3e-200", "0", "A"]]),
        SurvivalParams(),
    )
    dumped = json.dumps(result.model_dump(), allow_nan=False)
    assert "NaN" not in dumped and "Infinity" not in dumped
    for curve in result.curves:
        for point in curve.points:
            assert math.isfinite(point.survival)
    # Time scaling keeps the curve finite without changing the log-rank test.
    scaled = compute_survival(
        _input([["1", "1", "A"], ["2", "1", "B"], ["3", "0", "A"]]),
        SurvivalParams(),
    )
    assert scaled.log_rank.available is True
