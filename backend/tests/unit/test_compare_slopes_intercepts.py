from __future__ import annotations

import json
import math

import pytest
from pydantic import ValidationError

from app.stats.compare_slopes_intercepts import (
    CompareSlopesInterceptsInputError,
    compute_compare_slopes_intercepts,
)
from app.stats.compare_slopes_intercepts_models import (
    CompareSlopesInterceptsInput,
    CompareSlopesInterceptsParams,
    CompareSlopesInterceptsResult,
)

REFERENCE_ROWS = [
    ["1", "2.1", "5.0"],
    ["2", "3.9", "6.8"],
    ["3", "6.2", "8.9"],
    ["4", None, "10.7"],
    ["5", "10.1", "12.8"],
    ["6", "12.2", "bad"],
    ["7", "13.8", "16.8"],
    ["8", "16.1", "19.2"],
    ["9", "18.2", "21.0"],
    ["10", "20.1", "23.1"],
]


def make_input(
    rows: list[list[str | None]],
    *,
    columns: list[dict[str, str]] | None = None,
    kind: str = "xy",
) -> CompareSlopesInterceptsInput:
    return CompareSlopesInterceptsInput(
        table_id=1,
        table_name="Test",
        kind=kind,
        columns=columns
        or [
            {"title": "X", "role": "x"},
            {"title": "Y1", "role": "y"},
            {"title": "Y2", "role": "y"},
        ],
        rows=rows,
    )


def result(rows: list[list[str | None]], **params) -> CompareSlopesInterceptsResult:
    return compute_compare_slopes_intercepts(
        make_input(rows), CompareSlopesInterceptsParams(**params)
    )


def test_known_reference_values() -> None:
    r = result(REFERENCE_ROWS)
    assert r.x_column_index == 0
    assert r.x_column_title == "X"
    assert [line.title for line in r.lines] == ["Y1", "Y2"]
    y1, y2 = r.lines
    assert y1.n_pairs == 9
    assert y1.missing_pairs == 1
    assert y1.non_numeric_pairs == 0
    assert y1.slope == pytest.approx(2.0054, rel=1e-3)
    assert y1.intercept == pytest.approx(0.0471, abs=0.02)
    assert y2.n_pairs == 9
    assert y2.missing_pairs == 0
    assert y2.non_numeric_pairs == 1
    assert y2.slope == pytest.approx(2.0257, rel=1e-3)
    assert y2.intercept == pytest.approx(2.7824, abs=0.2)
    assert r.parallel_fit.available
    assert r.parallel_fit.common_slope is not None
    assert [line.title for line in r.parallel_fit.intercepts] == ["Y1", "Y2"]
    assert r.slope_test.available
    assert r.slope_test.df1 == 1
    assert r.slope_test.df2 == 14
    assert r.slope_test.f_statistic is not None
    assert r.slope_test.p_value is not None
    assert r.intercept_test.available
    assert r.intercept_test.df1 == 1
    assert r.intercept_test.df2 == 15
    assert r.intercept_test.f_statistic is not None
    assert r.intercept_test.p_value is not None
    assert "slope comparison" in r.summary
    assert "intercept comparison" in r.summary


def test_equal_slopes_and_unequal_intercepts() -> None:
    rows = [
        [str(x), str(y1), str(y2)]
        for x, y1, y2 in [
            (1, 3.0, 6.2),
            (2, 5.1, 7.9),
            (3, 6.9, 10.1),
            (4, 9.2, 12.2),
            (5, 10.8, 13.9),
            (6, 13.1, 16.1),
        ]
    ]
    r = result(rows)
    assert r.slope_test.available
    assert r.intercept_test.available
    assert r.slope_test.p_value is not None
    assert r.intercept_test.p_value is not None
    assert r.slope_test.p_value > 0.05
    assert r.intercept_test.p_value < 0.05
    assert r.intercept_test.note == "This test assumes equal slopes."
    assert r.slope_test.note is None


def test_both_tests_are_shown_when_slopes_differ() -> None:
    noise_a = [0.1, -0.2, 0.15, -0.05, 0.2, -0.1]
    noise_b = [-0.1, 0.15, -0.2, 0.05, 0.1, -0.15]
    rows = [
        [
            str(x),
            str(2.0 * x + 1.0 + noise_a[x - 1]),
            str(3.0 * x + 4.0 + noise_b[x - 1]),
        ]
        for x in range(1, 7)
    ]
    r = result(rows)
    assert r.slope_test.available
    assert r.intercept_test.available
    assert r.slope_test.p_value is not None
    assert r.slope_test.p_value < 0.05
    assert r.intercept_test.note == "This test assumes equal slopes."


def test_missing_and_non_numeric_counts_are_per_column() -> None:
    rows = [
        ["1", "2", "3"],
        ["2", "", "5"],
        ["3", "6", "bad"],
        ["4", "8", "9"],
        ["5", "10", "12"],
    ]
    r = result(rows)
    y1, y2 = r.lines
    assert y1.n_pairs == 4
    assert y1.missing_pairs == 1
    assert y1.non_numeric_pairs == 0
    assert y2.n_pairs == 4
    assert y2.missing_pairs == 0
    assert y2.non_numeric_pairs == 1


def test_parameters_are_echoed_and_alpha_drives_checks() -> None:
    rows = REFERENCE_ROWS
    low = result(rows, alpha=0.05)
    high = result(rows, alpha=0.5)
    assert low.params.alpha == 0.05
    assert high.params.alpha == 0.5
    low_checks = {check.name: check for check in low.checks}
    high_checks = {check.name: check for check in high.checks}
    assert set(low_checks) == {
        "Y1: residual normality",
        "Y1: residual independence",
        "Y2: residual normality",
        "Y2: residual independence",
    }
    assert "alpha = 0.05" in low_checks["Y1: residual independence"].detail
    assert "alpha = 0.5" in high_checks["Y1: residual independence"].detail


def test_unavailable_line_disables_tests_with_notes() -> None:
    short = result([["1", "2", "3"], ["2", "4", "5"], ["3", "6", ""], ["4", "8", ""]])
    y1, y2 = short.lines
    assert y1.available
    assert not y2.available
    assert y2.slope is None
    assert y2.intercept is None
    assert y2.note == "At least three paired observations are required."
    assert not short.parallel_fit.available
    assert not short.slope_test.available
    assert not short.intercept_test.available
    assert short.slope_test.f_statistic is None
    assert short.intercept_test.f_statistic is None
    assert "not available" in short.summary
    assert short.intercept_test.note is not None
    assert "assumes equal slopes" in short.intercept_test.note

    zero_x = result(
        [
            ["1", "2", "3"],
            ["1", "4", "5"],
            ["1", "6", "7"],
            ["2", None, "9"],
            ["2", None, "11"],
            ["2", None, "13"],
        ]
    )
    assert not zero_x.lines[0].available
    assert zero_x.lines[0].note == "X has zero variance; the line fit is undefined."
    assert zero_x.lines[1].available
    assert not zero_x.slope_test.available


def test_perfect_fit_makes_tests_unavailable() -> None:
    rows = [[str(x), str(2.0 * x + 1.0), str(2.0 * x + 3.0)] for x in range(1, 6)]
    r = result(rows)
    assert all(line.available for line in r.lines)
    assert not r.slope_test.available
    assert r.slope_test.f_statistic is None
    assert r.slope_test.note is not None
    assert not r.intercept_test.available
    assert r.intercept_test.f_statistic is None
    assert "assumes equal slopes" in (r.intercept_test.note or "")


def test_rejects_wrong_table_shape() -> None:
    column_table = make_input(
        [["1"]],
        columns=[{"title": "A", "role": "value"}],
        kind="column",
    )
    with pytest.raises(CompareSlopesInterceptsInputError, match="XY tables"):
        compute_compare_slopes_intercepts(column_table, CompareSlopesInterceptsParams())

    two_x = make_input(
        [["1", "2", "3"]],
        columns=[
            {"title": "X1", "role": "x"},
            {"title": "X2", "role": "x"},
            {"title": "Y1", "role": "y"},
            {"title": "Y2", "role": "y"},
        ],
    )
    with pytest.raises(CompareSlopesInterceptsInputError, match="exactly one X column"):
        compute_compare_slopes_intercepts(two_x, CompareSlopesInterceptsParams())

    one_y = make_input(
        [["1", "2"]],
        columns=[
            {"title": "X", "role": "x"},
            {"title": "Y1", "role": "y"},
        ],
    )
    with pytest.raises(CompareSlopesInterceptsInputError, match="exactly two Y columns"):
        compute_compare_slopes_intercepts(one_y, CompareSlopesInterceptsParams())

    three_y = make_input(
        [["1", "2", "3", "4"]],
        columns=[
            {"title": "X", "role": "x"},
            {"title": "Y1", "role": "y"},
            {"title": "Y2", "role": "y"},
            {"title": "Y3", "role": "y"},
        ],
    )
    with pytest.raises(CompareSlopesInterceptsInputError, match="exactly two Y columns"):
        compute_compare_slopes_intercepts(three_y, CompareSlopesInterceptsParams())


def test_invalid_parameters_are_rejected() -> None:
    with pytest.raises(ValidationError):
        CompareSlopesInterceptsParams(alpha=0.0)
    with pytest.raises(ValidationError):
        CompareSlopesInterceptsParams(alpha=1.0)


def test_result_is_json_safe() -> None:
    payload = result(REFERENCE_ROWS).model_dump()
    text = json.dumps(payload, allow_nan=False)
    assert "slope_test" in text
    assert math.isfinite(payload["slope_test"]["f_statistic"])
