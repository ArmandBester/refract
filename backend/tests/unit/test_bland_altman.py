from __future__ import annotations

import json
import math

import pytest

from app.stats.bland_altman import (
    BlandAltmanColumn,
    BlandAltmanInput,
    BlandAltmanInputError,
    BlandAltmanParams,
    compute_bland_altman,
)


def _input(
    rows: list[list[str | None]],
    *,
    columns: list[BlandAltmanColumn] | None = None,
    kind: str = "xy",
) -> BlandAltmanInput:
    return BlandAltmanInput(
        table_id=7,
        table_name="Methods",
        kind=kind,
        columns=columns
        or [
            BlandAltmanColumn(title="X", role="x"),
            BlandAltmanColumn(title="Y", role="y"),
        ],
        rows=rows,
    )


_ROWS: list[list[str | None]] = [["1", "2"], ["2", "4"], ["3", "5"], ["4", "7"]]


def test_bland_altman_defaults_and_summary() -> None:
    result = compute_bland_altman(_input(_ROWS), BlandAltmanParams())
    assert result.available is True
    assert result.params == BlandAltmanParams()
    assert result.params.confidence_level == 0.95
    assert result.params.alpha == 0.05
    assert result.x_column_index == 0
    assert result.x_column_title == "X"
    assert result.y_column_index == 1
    assert result.y_column_title == "Y"
    assert result.n_pairs == 4
    assert result.missing_pairs == 0
    assert result.non_numeric_pairs == 0
    assert result.bias == pytest.approx(2.0)
    assert result.sd_differences == pytest.approx(math.sqrt(2.0 / 3.0))
    assert result.bias_standard_error == pytest.approx(math.sqrt(2.0 / 3.0) / 2.0)
    assert result.bias_df == 3
    assert result.bias_t == pytest.approx(2.0 / (math.sqrt(2.0 / 3.0) / 2.0))
    assert result.bias_p_value is not None and result.bias_p_value < 0.05
    assert result.bias_ci_lower is not None and result.bias_ci_lower < 2.0
    assert result.bias_ci_upper is not None and result.bias_ci_upper > 2.0
    assert result.lower_loa is not None and result.upper_loa is not None
    assert result.lower_loa < result.bias < result.upper_loa
    assert result.lower_loa_ci_lower is not None
    assert result.lower_loa_ci_lower < result.lower_loa_ci_upper
    assert result.upper_loa_ci_lower < result.upper_loa_ci_upper
    assert [point.row_index for point in result.points] == [0, 1, 2, 3]
    assert [point.mean for point in result.points] == [1.5, 3.0, 4.0, 5.5]
    assert [point.difference for point in result.points] == [1.0, 2.0, 2.0, 3.0]
    assert "Bias = 2" in result.summary
    assert "statistically different from zero" in result.summary
    assert "limits of agreement" in result.summary
    assert result.notes == []
    assert result.proportional_available is True
    assert result.proportional_slope == pytest.approx(4.0 / 8.5)
    assert result.proportional_intercept == pytest.approx(2.0 - (4.0 / 8.5) * 3.5)
    assert result.proportional_slope_standard_error is not None
    assert result.proportional_slope_ci_lower < result.proportional_slope
    assert result.proportional_slope_ci_upper > result.proportional_slope
    assert result.proportional_t is not None and result.proportional_t > 0
    assert result.proportional_df == 2
    assert result.proportional_p_value is not None and result.proportional_p_value < 0.05
    assert "Proportional bias check" in result.summary
    assert [check.name for check in result.checks] == [
        "Numeric data",
        "Complete pairs",
        "Proportional bias",
        "Independent pairs",
    ]
    assert all(check.status == "passed" for check in result.checks[:2])
    assert result.checks[2].status == "warning"
    assert result.checks[3].status == "not_applicable"
    json.dumps(result.model_dump(), allow_nan=False)


def test_bland_altman_confidence_level_and_alpha_are_used() -> None:
    default = compute_bland_altman(_input(_ROWS), BlandAltmanParams())
    narrow = compute_bland_altman(_input(_ROWS), BlandAltmanParams(confidence_level=0.8))
    assert default.bias == pytest.approx(narrow.bias)
    default_width = default.upper_loa - default.lower_loa
    narrow_width = narrow.upper_loa - narrow.lower_loa
    assert narrow_width < default_width
    default_ci_width = default.bias_ci_upper - default.bias_ci_lower
    narrow_ci_width = narrow.bias_ci_upper - narrow.bias_ci_lower
    assert narrow_ci_width < default_ci_width
    default_slope_width = default.proportional_slope_ci_upper - default.proportional_slope_ci_lower
    narrow_slope_width = narrow.proportional_slope_ci_upper - narrow.proportional_slope_ci_lower
    assert narrow_slope_width < default_slope_width

    strict = compute_bland_altman(_input(_ROWS), BlandAltmanParams(alpha=0.01))
    assert strict.bias_p_value == pytest.approx(default.bias_p_value)
    assert strict.proportional_p_value == pytest.approx(default.proportional_p_value)
    assert "not statistically different from zero" in strict.summary
    proportional_check = next(check for check in strict.checks if check.name == "Proportional bias")
    assert proportional_check.status == "passed"


def test_bland_altman_zero_sd_and_missing_pairs() -> None:
    zero_sd = compute_bland_altman(
        _input([["1", "3"], ["2", "4"], ["3", "5"]]), BlandAltmanParams()
    )
    assert zero_sd.available is True
    assert zero_sd.bias == pytest.approx(2.0)
    assert zero_sd.sd_differences == pytest.approx(0.0)
    assert zero_sd.bias_standard_error == pytest.approx(0.0)
    assert zero_sd.bias_ci_lower == pytest.approx(2.0)
    assert zero_sd.bias_ci_upper == pytest.approx(2.0)
    assert zero_sd.lower_loa == pytest.approx(2.0)
    assert zero_sd.upper_loa == pytest.approx(2.0)
    assert zero_sd.bias_t is None
    assert zero_sd.bias_p_value is None
    assert any("standard deviation of the differences is zero" in note for note in zero_sd.notes)
    assert "not available" in zero_sd.summary
    assert zero_sd.proportional_available is True
    assert zero_sd.proportional_slope == pytest.approx(0.0)
    assert zero_sd.proportional_slope_standard_error == pytest.approx(0.0)
    assert zero_sd.proportional_t is None
    assert zero_sd.proportional_p_value is None
    assert any("regression residuals are zero" in note for note in zero_sd.notes)
    assert "the slope test is not available" in zero_sd.summary
    zero_sd_check = next(check for check in zero_sd.checks if check.name == "Proportional bias")
    assert zero_sd_check.status == "not_applicable"

    mixed = compute_bland_altman(
        _input([["1", "2"], ["2", "abc"], [None, "4"], ["3", "5"], ["4", "7"]]),
        BlandAltmanParams(),
    )
    assert mixed.available is True
    assert mixed.n_pairs == 3
    assert mixed.non_numeric_pairs == 1
    assert mixed.missing_pairs == 1
    assert any("non-numeric" in note for note in mixed.notes)
    numeric_check = next(check for check in mixed.checks if check.name == "Numeric data")
    assert numeric_check.status == "warning"


def test_bland_altman_unavailable_and_extreme_values() -> None:
    single = compute_bland_altman(_input([["1", "2"]]), BlandAltmanParams())
    assert single.available is False
    assert single.n_pairs == 1
    assert single.bias is None
    assert single.points == []
    assert any("At least two" in note for note in single.notes)
    assert "not available" in single.summary
    assert any(check.status == "warning" for check in single.checks)
    assert single.proportional_available is False
    assert single.proportional_slope is None

    two_pairs = compute_bland_altman(_input([["1", "2"], ["2", "4"]]), BlandAltmanParams())
    assert two_pairs.available is True
    assert two_pairs.proportional_available is False
    assert two_pairs.proportional_slope is None
    assert any("three complete pairs" in note for note in two_pairs.notes)

    equal_means = compute_bland_altman(
        _input([["8", "12"], ["9", "11"], ["10", "10"], ["11", "9"]]),
        BlandAltmanParams(),
    )
    assert equal_means.available is True
    assert equal_means.proportional_available is False
    assert equal_means.proportional_slope is None
    assert any("zero variance" in note for note in equal_means.notes)

    empty = compute_bland_altman(_input([[None, "2"], ["abc", None]]), BlandAltmanParams())
    assert empty.available is False
    assert empty.n_pairs == 0
    assert empty.missing_pairs == 1
    assert empty.non_numeric_pairs == 1
    assert empty.points == []

    extreme = compute_bland_altman(
        _input([["1e308", "-1e308"], ["-1e308", "1e308"]]),
        BlandAltmanParams(),
    )
    assert extreme.available is False
    assert extreme.bias is None
    assert extreme.proportional_available is False
    assert extreme.proportional_slope is None
    assert extreme.points == []
    assert any("too large" in note for note in extreme.notes)
    pairs_check = next(check for check in extreme.checks if check.name == "Complete pairs")
    assert pairs_check.status == "warning"
    assert "too large" in pairs_check.detail
    json.dumps(extreme.model_dump(), allow_nan=False)

    extreme_three = compute_bland_altman(
        _input(
            [
                ["1e308", "-1e308"],
                ["-1e308", "1e308"],
                ["1e308", "-1e308"],
            ]
        ),
        BlandAltmanParams(),
    )
    assert extreme_three.available is False
    assert extreme_three.proportional_available is False
    extreme_check = next(
        check for check in extreme_three.checks if check.name == "Proportional bias"
    )
    assert extreme_check.status == "not_applicable"
    assert "too large" in extreme_check.detail


def test_bland_altman_validation_errors() -> None:
    for kwargs in (
        {"confidence_level": 0.0},
        {"confidence_level": 1.0},
        {"alpha": 0.0},
        {"alpha": 1.0},
    ):
        with pytest.raises(ValueError):
            BlandAltmanParams(**kwargs)

    with pytest.raises(BlandAltmanInputError, match="XY tables"):
        compute_bland_altman(_input(_ROWS, kind="column"), BlandAltmanParams())
    with pytest.raises(BlandAltmanInputError, match="only allow x and y"):
        compute_bland_altman(
            _input(
                _ROWS,
                columns=[
                    BlandAltmanColumn(title="X", role="value"),
                    BlandAltmanColumn(title="Y", role="y"),
                ],
            ),
            BlandAltmanParams(),
        )
    with pytest.raises(BlandAltmanInputError, match="exactly one X column"):
        compute_bland_altman(
            _input(
                _ROWS,
                columns=[
                    BlandAltmanColumn(title="Y1", role="y"),
                    BlandAltmanColumn(title="Y2", role="y"),
                ],
            ),
            BlandAltmanParams(),
        )
    with pytest.raises(BlandAltmanInputError, match="exactly one X column"):
        compute_bland_altman(
            _input(
                _ROWS,
                columns=[
                    BlandAltmanColumn(title="X1", role="x"),
                    BlandAltmanColumn(title="X2", role="x"),
                    BlandAltmanColumn(title="Y", role="y"),
                ],
            ),
            BlandAltmanParams(),
        )
    with pytest.raises(BlandAltmanInputError, match="exactly one Y column"):
        compute_bland_altman(
            _input(_ROWS, columns=[BlandAltmanColumn(title="X", role="x")]),
            BlandAltmanParams(),
        )
