from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

from app.stats.bland_altman import (
    BlandAltmanColumn,
    BlandAltmanInput,
    BlandAltmanParams,
    compute_bland_altman,
)

GOLDEN_DIR = Path(__file__).parent / "bland_altman"


def _assert_close(actual: float | None, expected: float | None, *, label: str) -> None:
    if expected is None:
        assert actual is None, f"{label}: expected None, got {actual!r}"
        return
    assert actual is not None, f"{label}: expected {expected!r}, got None"
    assert actual == pytest.approx(expected, rel=1e-9, abs=1e-12), (
        f"{label}: expected {expected!r}, got {actual!r}"
    )


def _input(file_name: str) -> BlandAltmanInput:
    with (GOLDEN_DIR / file_name).open(newline="", encoding="utf-8") as handle:
        rows = list(csv.reader(handle))
    header = rows[0]
    body: list[list[str | None]] = [
        [cell if cell != "" else None for cell in row] for row in rows[1:]
    ]
    columns = [
        BlandAltmanColumn(title=header[0], role="x"),
        BlandAltmanColumn(title=header[1], role="y"),
    ]
    return BlandAltmanInput(
        table_id=93,
        table_name="Bland-Altman golden data",
        kind="xy",
        columns=columns,
        rows=body,
    )


def test_bland_altman_golden_against_r() -> None:
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    assert len(expected["cases"]) >= 8

    for case in expected["cases"]:
        params = BlandAltmanParams(**case["params"])
        result = compute_bland_altman(_input(case["input_file"]), params)
        label = case["name"]

        assert result.table_id == 93
        assert result.table_name == "Bland-Altman golden data"
        assert result.kind == "xy"
        assert result.params == params
        assert result.x_column_title == "X"
        assert result.y_column_title == "Y"

        want = case["result"]
        assert result.available is want["available"], f"{label}: available"
        assert result.n_pairs == want["n_pairs"], f"{label}: n_pairs"
        assert result.missing_pairs == want["missing_pairs"], f"{label}: missing"
        assert result.non_numeric_pairs == want["non_numeric_pairs"], f"{label}: non_numeric"
        _assert_close(result.bias, want["bias"], label=f"{label}.bias")
        _assert_close(result.sd_differences, want["sd_differences"], label=f"{label}.sd")
        _assert_close(
            result.bias_standard_error,
            want["bias_standard_error"],
            label=f"{label}.se",
        )
        _assert_close(result.bias_ci_lower, want["bias_ci_lower"], label=f"{label}.ci_lower")
        _assert_close(result.bias_ci_upper, want["bias_ci_upper"], label=f"{label}.ci_upper")
        _assert_close(result.bias_t, want["bias_t"], label=f"{label}.t")
        assert result.bias_df == want["bias_df"], f"{label}: df"
        _assert_close(result.bias_p_value, want["bias_p_value"], label=f"{label}.p")
        _assert_close(result.lower_loa, want["lower_loa"], label=f"{label}.lower_loa")
        _assert_close(result.upper_loa, want["upper_loa"], label=f"{label}.upper_loa")
        _assert_close(
            result.lower_loa_ci_lower,
            want["lower_loa_ci_lower"],
            label=f"{label}.lower_loa_ci_lower",
        )
        _assert_close(
            result.lower_loa_ci_upper,
            want["lower_loa_ci_upper"],
            label=f"{label}.lower_loa_ci_upper",
        )
        _assert_close(
            result.upper_loa_ci_lower,
            want["upper_loa_ci_lower"],
            label=f"{label}.upper_loa_ci_lower",
        )
        _assert_close(
            result.upper_loa_ci_upper,
            want["upper_loa_ci_upper"],
            label=f"{label}.upper_loa_ci_upper",
        )
        assert result.proportional_available is want["proportional_available"], (
            f"{label}: proportional_available"
        )
        _assert_close(
            result.proportional_slope,
            want["proportional_slope"],
            label=f"{label}.proportional_slope",
        )
        _assert_close(
            result.proportional_intercept,
            want["proportional_intercept"],
            label=f"{label}.proportional_intercept",
        )
        _assert_close(
            result.proportional_slope_standard_error,
            want["proportional_slope_standard_error"],
            label=f"{label}.proportional_se",
        )
        _assert_close(
            result.proportional_slope_ci_lower,
            want["proportional_slope_ci_lower"],
            label=f"{label}.proportional_ci_lower",
        )
        _assert_close(
            result.proportional_slope_ci_upper,
            want["proportional_slope_ci_upper"],
            label=f"{label}.proportional_ci_upper",
        )
        _assert_close(
            result.proportional_t,
            want["proportional_t"],
            label=f"{label}.proportional_t",
        )
        assert result.proportional_df == want["proportional_df"], f"{label}: proportional_df"
        _assert_close(
            result.proportional_p_value,
            want["proportional_p_value"],
            label=f"{label}.proportional_p",
        )
        assert len(result.points) == len(want["points"]), f"{label}: point count"
        for point, want_point in zip(result.points, want["points"], strict=True):
            assert point.row_index == want_point["row_index"], f"{label}: row_index"
            _assert_close(point.mean, want_point["mean"], label=f"{label}.mean")
            _assert_close(point.difference, want_point["difference"], label=f"{label}.difference")

        assert result.checks, f"{label}: checks missing"
        assert all(check.detail for check in result.checks)
        assert result.summary, f"{label}: summary missing"
        json.dumps(result.model_dump(), allow_nan=False)
