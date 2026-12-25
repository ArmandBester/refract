from __future__ import annotations

import csv
import json
import math
from pathlib import Path

from app.stats.compare_slopes_intercepts import compute_compare_slopes_intercepts
from app.stats.compare_slopes_intercepts_models import (
    CompareSlopesInterceptsColumn,
    CompareSlopesInterceptsInput,
    CompareSlopesInterceptsParams,
)

GOLDEN_DIR = Path(__file__).resolve().parents[1] / "golden" / "compare_slopes_intercepts"


def _load_input() -> list[list[str | None]]:
    with (GOLDEN_DIR / "input.csv").open(newline="", encoding="utf-8") as handle:
        rows = list(csv.reader(handle))
    return [[cell if cell != "" else None for cell in row] for row in rows[1:]]


def _assert_close(actual, expected, *, label: str) -> None:
    if expected is None:
        assert actual is None, f"{label}: expected None, got {actual!r}"
        return
    assert actual is not None, f"{label}: expected {expected!r}, got None"
    assert math.isclose(actual, expected, rel_tol=1e-7, abs_tol=1e-9), (
        f"{label}: expected {expected!r}, got {actual!r}"
    )


def _assert_test(actual, expected, *, label: str) -> None:
    assert actual.available is expected["available"]
    _assert_close(actual.f_statistic, expected["f_statistic"], label=f"{label}.f")
    assert actual.df1 == expected["df1"]
    assert actual.df2 == expected["df2"]
    _assert_close(actual.p_value, expected["p_value"], label=f"{label}.p")
    _assert_close(
        actual.full_residual_sum_of_squares,
        expected["full_residual_sum_of_squares"],
        label=f"{label}.full_rss",
    )
    _assert_close(
        actual.reduced_residual_sum_of_squares,
        expected["reduced_residual_sum_of_squares"],
        label=f"{label}.reduced_rss",
    )


def test_compare_slopes_intercepts_golden() -> None:
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    rows = _load_input()
    data = CompareSlopesInterceptsInput(
        table_id=1,
        table_name="golden",
        kind="xy",
        columns=[
            CompareSlopesInterceptsColumn(title="X", role="x"),
            CompareSlopesInterceptsColumn(title="Y1", role="y"),
            CompareSlopesInterceptsColumn(title="Y2", role="y"),
        ],
        rows=rows,
    )
    for case in expected["cases"]:
        result = compute_compare_slopes_intercepts(
            data, CompareSlopesInterceptsParams(**case["params"])
        )
        assert result.x_column_index == case["x_column_index"]
        assert result.x_column_title == case["x_column_title"]
        assert len(result.lines) == len(case["lines"])
        for line, want in zip(result.lines, case["lines"], strict=True):
            assert line.column_index == want["column_index"]
            assert line.title == want["title"]
            assert line.n_pairs == want["n_pairs"]
            assert line.missing_pairs == want["missing_pairs"]
            assert line.non_numeric_pairs == want["non_numeric_pairs"]
            assert line.available is True
            _assert_close(line.slope, want["slope"], label=f"{line.title}.slope")
            _assert_close(line.intercept, want["intercept"], label=f"{line.title}.intercept")
            assert line.residual_degrees_of_freedom == want["residual_degrees_of_freedom"]

        want_parallel = case["parallel_fit"]
        assert result.parallel_fit.available is want_parallel["available"]
        _assert_close(
            result.parallel_fit.common_slope,
            want_parallel["common_slope"],
            label="parallel.common_slope",
        )
        for actual_intercept, want_intercept in zip(
            result.parallel_fit.intercepts, want_parallel["intercepts"], strict=True
        ):
            assert actual_intercept.title == want_intercept["title"]
            _assert_close(
                actual_intercept.intercept,
                want_intercept["intercept"],
                label=f"parallel.{actual_intercept.title}.intercept",
            )

        _assert_test(result.slope_test, case["slope_test"], label="slope_test")
        _assert_test(result.intercept_test, case["intercept_test"], label="intercept_test")
        assert result.intercept_test.note == "This test assumes equal slopes."
