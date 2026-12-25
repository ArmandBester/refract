from __future__ import annotations

import json
import math

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from pydantic import ValidationError
from scipy import stats

from app.stats.nonlinear_model_comparison import compute_nonlinear_model_comparison
from app.stats.nonlinear_model_comparison_models import (
    NonlinearModelComparisonInputError,
    NonlinearModelComparisonParams,
    NonlinearModelSpec,
)
from app.stats.nonlinear_model_comparison_stats import (
    compare_aicc,
    information_criteria,
    nested_f_test,
)
from app.stats.nonlinear_regression_models import NonlinearRegressionInput


def make_input(
    rows: list[list[str | None]],
    *,
    kind: str = "xy",
    x_title: str = "X",
    y_titles: list[str] | None = None,
) -> NonlinearRegressionInput:
    columns = [{"title": x_title, "role": "x"}]
    columns.extend({"title": title, "role": "y"} for title in (y_titles or ["Y"]))
    return NonlinearRegressionInput(
        table_id=1,
        table_name="Test",
        kind=kind,
        columns=columns,
        rows=rows,
    )


def linear_spec(**overrides: object) -> NonlinearModelSpec:
    values: dict[str, object] = {"equation": "linear"}
    values.update(overrides)
    return NonlinearModelSpec(**values)  # type: ignore[arg-type]


def comparison_params(**overrides: object) -> NonlinearModelComparisonParams:
    values: dict[str, object] = {
        "model_a": linear_spec(fixed_values={"Intercept": 0.0}),
        "model_b": linear_spec(),
        "nested": "a_in_b",
    }
    values.update(overrides)
    return NonlinearModelComparisonParams(**values)  # type: ignore[arg-type]


def linear_rows(count: int = 8) -> list[list[str | None]]:
    return [[str(x), str(2.0 + 3.0 * x + (0.2 if x % 2 else -0.2))] for x in range(1, count + 1)]


CUSTOM_LINE = {"expression": "a + b * X", "parameters": ["a", "b"]}


def custom_spec(**overrides: object) -> NonlinearModelSpec:
    values: dict[str, object] = {
        "equation": "custom",
        "custom_equation": CUSTOM_LINE,
        "initial_values": {"a": 0.0, "b": 3.0},
    }
    values.update(overrides)
    return NonlinearModelSpec(**values)  # type: ignore[arg-type]


def test_information_criteria_match_base_r_definition() -> None:
    aic, aicc, note = information_criteria(6, 0.128, 0.0, 2)
    assert aic == pytest.approx(-0.05764451, abs=1e-7)
    expected_aicc = aic + 2 * 3 * 4 / (6 - 3 - 1)
    assert aicc == pytest.approx(expected_aicc, abs=1e-7)
    assert note is None

    weighted_aic, weighted_aicc, weighted_note = information_criteria(6, 0.00363307, -21.59112, 2)
    assert weighted_aic == pytest.approx(0.1617582, abs=1e-5)
    assert weighted_aicc == pytest.approx(weighted_aic + 12.0, abs=1e-5)
    assert weighted_note is None


def test_information_criteria_edge_cases_return_notes() -> None:
    aic, aicc, note = information_criteria(3, 0.5, 0.0, 2)
    assert aic is not None and math.isfinite(aic)
    assert aicc is None
    assert note is not None and "n > K + 1" in note

    aic, aicc, note = information_criteria(4, 0.5, 0.0, 2)
    assert aic is not None and aicc is None
    assert note is not None

    aic, aicc, note = information_criteria(5, 0.5, 0.0, 2)
    assert aic is not None and aicc is not None and note is None

    assert information_criteria(5, 0.0, 0.0, 2)[:2] == (None, None)
    assert information_criteria(5, float("nan"), 0.0, 2)[:2] == (None, None)
    assert information_criteria(5, 0.5, float("inf"), 2)[:2] == (None, None)


def test_aicc_comparison_preferred_model_weights_and_ties() -> None:
    result = compare_aicc(1.0, 3.0)
    assert result.available is True
    assert result.delta_aicc_a == 0.0
    assert result.delta_aicc_b == pytest.approx(2.0)
    weight_a = 1.0 / (1.0 + math.exp(-1.0))
    assert result.akaike_weight_a == pytest.approx(weight_a)
    assert result.akaike_weight_b == pytest.approx(1.0 - weight_a)
    assert result.akaike_weight_a is not None
    assert result.akaike_weight_b is not None
    assert result.akaike_weight_a + result.akaike_weight_b == pytest.approx(1.0)
    assert result.preferred == "a"

    reversed_result = compare_aicc(3.0, 1.0)
    assert reversed_result.preferred == "b"
    assert reversed_result.akaike_weight_b == pytest.approx(weight_a)

    tied = compare_aicc(2.0, 2.0)
    assert tied.preferred == "tie"
    assert tied.akaike_weight_a == pytest.approx(0.5)
    assert tied.akaike_weight_b == pytest.approx(0.5)

    missing_a = compare_aicc(None, 1.0)
    assert missing_a.available is False
    assert missing_a.preferred is None
    assert missing_a.delta_aicc_a is None
    assert missing_a.note is not None and "model A" in missing_a.note
    missing_b = compare_aicc(1.0, None)
    assert missing_b.note is not None and "model B" in missing_b.note
    missing_both = compare_aicc(None, None)
    assert missing_both.available is False
    assert missing_both.note is not None


def test_nested_f_test_formulas_and_guards() -> None:
    none = nested_f_test(
        "none",
        available_a=True,
        available_b=True,
        n_a=10,
        n_b=10,
        fitted_a=2,
        fitted_b=3,
        rss_a=0.10,
        rss_b=0.02,
    )
    assert none.available is False
    assert none.note is not None

    result = nested_f_test(
        "a_in_b",
        available_a=True,
        available_b=True,
        n_a=10,
        n_b=10,
        fitted_a=2,
        fitted_b=3,
        rss_a=0.10,
        rss_b=0.02,
    )
    assert result.available is True
    assert result.f == pytest.approx(28.0)
    assert result.df_numerator == 1
    assert result.df_denominator == 7
    assert result.p_value == pytest.approx(float(stats.f.sf(28.0, 1, 7)))
    assert result.note is None

    reversed_result = nested_f_test(
        "b_in_a",
        available_a=True,
        available_b=True,
        n_a=10,
        n_b=10,
        fitted_a=3,
        fitted_b=2,
        rss_a=0.02,
        rss_b=0.10,
    )
    assert reversed_result.f == pytest.approx(28.0)

    equal = nested_f_test(
        "a_in_b",
        available_a=True,
        available_b=True,
        n_a=10,
        n_b=10,
        fitted_a=2,
        fitted_b=3,
        rss_a=0.02,
        rss_b=0.02,
    )
    assert equal.available is True
    assert equal.f == 0.0
    assert equal.p_value == 1.0

    reduced_smaller = nested_f_test(
        "a_in_b",
        available_a=True,
        available_b=True,
        n_a=10,
        n_b=10,
        fitted_a=2,
        fitted_b=3,
        rss_a=0.01,
        rss_b=0.02,
    )
    assert reduced_smaller.available is False
    assert reduced_smaller.f is None
    assert reduced_smaller.note is not None

    assert not nested_f_test(
        "a_in_b",
        available_a=False,
        available_b=True,
        n_a=10,
        n_b=10,
        fitted_a=2,
        fitted_b=3,
        rss_a=0.10,
        rss_b=0.02,
    ).available
    assert not nested_f_test(
        "a_in_b",
        available_a=True,
        available_b=True,
        n_a=9,
        n_b=10,
        fitted_a=2,
        fitted_b=3,
        rss_a=0.10,
        rss_b=0.02,
    ).available
    assert not nested_f_test(
        "a_in_b",
        available_a=True,
        available_b=True,
        n_a=10,
        n_b=10,
        fitted_a=3,
        fitted_b=2,
        rss_a=0.10,
        rss_b=0.02,
    ).available
    assert not nested_f_test(
        "a_in_b",
        available_a=True,
        available_b=True,
        n_a=10,
        n_b=10,
        fitted_a=2,
        fitted_b=2,
        rss_a=0.10,
        rss_b=0.02,
    ).available
    assert not nested_f_test(
        "a_in_b",
        available_a=True,
        available_b=True,
        n_a=10,
        n_b=10,
        fitted_a=2,
        fitted_b=3,
        rss_a=0.10,
        rss_b=0.0,
    ).available
    assert not nested_f_test(
        "a_in_b",
        available_a=True,
        available_b=True,
        n_a=10,
        n_b=10,
        fitted_a=2,
        fitted_b=3,
        rss_a=0.10,
        rss_b=float("nan"),
    ).available


def test_model_spec_and_params_validation() -> None:
    with pytest.raises(ValidationError):
        NonlinearModelComparisonParams()  # type: ignore[call-arg]
    with pytest.raises(ValidationError, match="fewer fitted parameters"):
        comparison_params(nested="a_in_b", model_a=linear_spec(), model_b=linear_spec())
    with pytest.raises(ValidationError, match="fewer fitted parameters"):
        comparison_params(
            nested="b_in_a",
            model_a=linear_spec(fixed_values={"Intercept": 0.0}),
            model_b=linear_spec(),
        )
    with pytest.raises(ValidationError, match="Unknown fixed"):
        comparison_params(model_a=linear_spec(fixed_values={"Bad": 1.0}))
    with pytest.raises(ValidationError, match="Unknown bound"):
        comparison_params(model_a=linear_spec(bounds={"Bad": {"lower": 1.0}}))
    with pytest.raises(ValidationError, match="name every free parameter"):
        comparison_params(model_a=linear_spec(initial_values={"Intercept": 1.0}))
    with pytest.raises(ValidationError):
        comparison_params(weight_by="bad")
    with pytest.raises(ValidationError):
        comparison_params(confidence_level=1.0)
    with pytest.raises(ValidationError):
        comparison_params(alpha=0.0)


def test_custom_model_spec_validation_and_nested_counts() -> None:
    reduced = custom_spec(
        fixed_values={"a": 2.0},
        initial_values={"b": 3.0},
    )
    full = custom_spec()
    params = comparison_params(model_a=reduced, model_b=full, nested="a_in_b")
    assert params.model_a.fitted_parameter_count == 1
    assert params.model_b.fitted_parameter_count == 2
    dumped = params.model_dump(mode="json")
    assert dumped["model_a"]["custom_equation"] == CUSTOM_LINE
    assert dumped["model_b"]["custom_equation"] == CUSTOM_LINE

    all_fixed = custom_spec(
        fixed_values={"a": 2.0, "b": 3.0},
        initial_values=None,
    )
    assert all_fixed.fitted_parameter_count == 0

    with pytest.raises(ValidationError, match="custom_equation is required"):
        custom_spec(custom_equation=None)
    with pytest.raises(ValidationError, match="initial values"):
        custom_spec(initial_values=None)
    with pytest.raises(ValidationError):
        linear_spec(custom_equation=CUSTOM_LINE)
    with pytest.raises(ValidationError, match="Unknown fixed"):
        custom_spec(fixed_values={"Bad": 1.0}, initial_values={"a": 0.0, "b": 3.0})
    with pytest.raises(ValidationError, match="Unknown bound"):
        custom_spec(bounds={"Bad": {"lower": 1.0}})
    with pytest.raises(ValidationError):
        custom_spec(custom_equation={"expression": "a + gamma(X)", "parameters": ["a"]})


def test_custom_vs_builtin_nested_comparison() -> None:
    result = compute_nonlinear_model_comparison(
        make_input(linear_rows()),
        comparison_params(
            model_a=custom_spec(fixed_values={"a": 0.0}, initial_values={"b": 3.0}),
            model_b=linear_spec(),
            nested="a_in_b",
        ),
    )
    yr = result.y_results[0]
    assert yr.model_a.available is True and yr.model_b.available is True
    assert yr.model_a.equation == "custom"
    assert yr.model_a.equation_label == "user-defined equation"
    assert yr.model_a.formula == "Y = a + b * X"
    assert yr.model_a.fitted_parameter_count == 1
    assert yr.model_a.parameters[0].fixed is True
    assert yr.extra_sum_of_squares_f.available is True
    assert result.params.model_a.custom_equation is not None
    json.dumps(result.model_dump(), allow_nan=False)


def test_custom_vs_custom_weighted_bounds_and_fixed_values() -> None:
    rows = linear_rows() + [["9", "0"]]
    result = compute_nonlinear_model_comparison(
        make_input(rows),
        comparison_params(
            model_a=custom_spec(
                initial_values={"a": 0.0, "b": 3.0},
                bounds={"b": {"lower": 2.5, "upper": 3.5}},
            ),
            model_b=custom_spec(
                fixed_values={"a": 2.0},
                initial_values={"b": 3.0},
            ),
            nested="b_in_a",
            weight_by="inverse_y_squared",
        ),
    )
    yr = result.y_results[0]
    assert yr.weighted_out_pairs == 1
    assert yr.model_a.n == 8 and yr.model_b.n == 8
    assert yr.model_a.equation == "custom" and yr.model_b.equation == "custom"
    assert yr.model_a.fitted_parameter_count == 2
    assert yr.model_b.fitted_parameter_count == 1
    assert yr.extra_sum_of_squares_f.available is True
    assert yr.model_a.aicc is not None and yr.model_b.aicc is not None


def test_custom_non_finite_curve_keeps_other_model_and_notes() -> None:
    result = compute_nonlinear_model_comparison(
        make_input(linear_rows()),
        comparison_params(
            model_a=custom_spec(
                custom_equation={"expression": "sqrt(-X) + a", "parameters": ["a"]},
                initial_values={"a": 1.0},
            ),
            model_b=linear_spec(),
            nested="none",
        ),
    )
    yr = result.y_results[0]
    assert yr.model_a.available is False
    assert yr.model_a.note is not None
    assert "could not be evaluated" in yr.model_a.note
    assert yr.model_b.available is True
    assert yr.aicc_comparison.available is False
    assert yr.aicc_comparison.note is not None
    assert "not available" in result.summary


def test_compute_nested_comparison_reports_models_and_tests() -> None:
    rows = [
        ["0", "10.0"],
        ["1", "7.0"],
        ["2", "5.3"],
        ["3", "4.0"],
        ["4", "3.4"],
        ["5", "2.8"],
        ["6", "2.6"],
        ["7", "2.3"],
        ["8", "2.3"],
    ]
    data = make_input(rows)
    params = comparison_params(
        model_a=NonlinearModelSpec(
            equation="one_phase_decay",
            fixed_values={"Plateau": 2.0},
            initial_values={"Span": 8.0, "k": 0.4},
        ),
        model_b=NonlinearModelSpec(
            equation="one_phase_decay",
            initial_values={"Plateau": 2.0, "Span": 8.0, "k": 0.4},
        ),
        nested="a_in_b",
    )
    result = compute_nonlinear_model_comparison(data, params)
    assert result.table_name == "Test"
    assert result.x_column_title == "X"
    assert result.x_column_index == 0
    assert len(result.y_results) == 1
    yr = result.y_results[0]
    assert yr.title == "Y"
    assert yr.n_pairs == 9
    assert yr.weighted_out_pairs == 0
    assert yr.model_a.available is True
    assert yr.model_b.available is True
    assert yr.model_a.fitted_parameter_count == 2
    assert yr.model_b.fitted_parameter_count == 3
    assert yr.model_a.residual_degrees_of_freedom == 7
    assert yr.model_b.residual_degrees_of_freedom == 6
    assert yr.model_a.rss is not None and yr.model_b.rss is not None
    assert yr.model_a.rss >= yr.model_b.rss
    assert yr.model_a.aic is not None and yr.model_a.aicc is not None
    assert yr.model_b.aic is not None and yr.model_b.aicc is not None
    assert [p.name for p in yr.model_a.parameters] == ["Plateau", "Span", "k"]
    assert yr.model_a.parameters[0].fixed is True
    assert yr.model_a.parameters[0].estimate == 2.0
    assert yr.model_a.initial_values == {"Plateau": 2.0, "Span": 8.0, "k": 0.4}
    assert yr.aicc_comparison.available is True
    assert yr.aicc_comparison.preferred in {"a", "b", "tie"}
    assert yr.extra_sum_of_squares_f.available is True
    assert yr.extra_sum_of_squares_f.df_numerator == 1
    assert yr.extra_sum_of_squares_f.df_denominator == 6
    assert yr.extra_sum_of_squares_f.p_value is not None
    names = {check.name for check in result.checks}
    assert names == {
        "Y (model A): residual normality",
        "Y (model A): residual independence",
        "Y (model B): residual normality",
        "Y (model B): residual independence",
    }
    assert "Y" in result.summary
    json.dumps(result.model_dump(), allow_nan=False)


def test_non_nested_comparison_skips_f_test() -> None:
    result = compute_nonlinear_model_comparison(
        make_input(linear_rows()),
        comparison_params(
            model_a=linear_spec(),
            model_b=NonlinearModelSpec(
                equation="exponential_growth",
                initial_values={"Y0": 1.0, "k": 0.2},
            ),
            nested="none",
        ),
    )
    yr = result.y_results[0]
    assert yr.aicc_comparison.available is True
    assert yr.extra_sum_of_squares_f.available is False
    assert yr.extra_sum_of_squares_f.note is not None


def test_weighted_comparison_excludes_invalid_rows_and_counts() -> None:
    rows = linear_rows() + [["9", "0"]]
    result = compute_nonlinear_model_comparison(
        make_input(rows),
        comparison_params(weight_by="inverse_y_squared"),
    )
    yr = result.y_results[0]
    assert yr.n_pairs == 9
    assert yr.weighted_out_pairs == 1
    assert yr.model_a.available is True and yr.model_b.available is True
    assert yr.model_a.n == 8 and yr.model_b.n == 8
    assert yr.model_a.note is not None and "excluded" in yr.model_a.note
    assert yr.extra_sum_of_squares_f.available is True


def test_multiple_y_columns_and_missing_non_numeric_pairs() -> None:
    data = NonlinearRegressionInput(
        table_id=1,
        table_name="Test",
        kind="xy",
        columns=[
            {"title": "X", "role": "x"},
            {"title": "Y1", "role": "y"},
            {"title": "Y2", "role": "y"},
        ],
        rows=[
            ["1", "5.2", "7"],
            ["2", "8.1", "bad"],
            ["3", "10.9", "14"],
            ["4", "14.2", "17"],
            ["5", "16.8", "20"],
            ["6", "20.1", "23"],
            ["", "20", "23"],
        ],
    )
    result = compute_nonlinear_model_comparison(data, comparison_params())
    assert len(result.y_results) == 2
    y1, y2 = result.y_results
    assert y1.title == "Y1" and y2.title == "Y2"
    assert y1.n_pairs == 6 and y2.n_pairs == 5
    assert y1.missing_pairs == 1 and y1.non_numeric_pairs == 0
    assert y2.missing_pairs == 1 and y2.non_numeric_pairs == 1
    assert all(yr.aicc_comparison.available for yr in result.y_results)
    json.dumps(result.model_dump(), allow_nan=False)


def test_one_model_failure_keeps_other_model_and_marks_tests_unavailable() -> None:
    rows = [["1", "2"], ["2", "4"], ["3", "7"], ["4", "9"]]
    result = compute_nonlinear_model_comparison(
        make_input(rows),
        comparison_params(
            model_a=linear_spec(fixed_values={"Intercept": 0.0}),
            model_b=NonlinearModelSpec(
                equation="gaussian",
                initial_values={
                    "Baseline": 1.0,
                    "Amplitude": 1.0,
                    "Mean": 2.0,
                    "SD": 1.0,
                },
            ),
            nested="none",
        ),
    )
    yr = result.y_results[0]
    assert yr.model_a.available is True
    assert yr.model_b.available is False
    assert yr.model_b.note is not None
    assert yr.aicc_comparison.available is False
    assert yr.extra_sum_of_squares_f.available is False
    assert "not available" in result.summary


def test_bounds_and_fixed_values_are_echoed_in_fit_summary() -> None:
    rows = linear_rows()
    result = compute_nonlinear_model_comparison(
        make_input(rows),
        comparison_params(
            model_a=linear_spec(
                initial_values={"Intercept": 0.0, "Slope": 3.0},
                bounds={"Slope": {"lower": 2.5, "upper": 3.5}},
            ),
            model_b=linear_spec(
                fixed_values={"Intercept": 0.0},
                initial_values={"Slope": 2.5},
            ),
            nested="b_in_a",
        ),
    )
    yr = result.y_results[0]
    assert yr.model_a.initial_values == {"Intercept": 0.0, "Slope": 3.0}
    assert yr.model_b.initial_values == {"Intercept": 0.0, "Slope": 2.5}
    assert yr.extra_sum_of_squares_f.available is True


def test_invalid_table_input_raises_input_error() -> None:
    with pytest.raises(NonlinearModelComparisonInputError, match="XY tables"):
        compute_nonlinear_model_comparison(
            make_input([["1", "2"]], kind="column"), comparison_params()
        )
    two_x = NonlinearRegressionInput(
        table_id=1,
        table_name="Test",
        kind="xy",
        columns=[
            {"title": "X1", "role": "x"},
            {"title": "X2", "role": "x"},
            {"title": "Y", "role": "y"},
        ],
        rows=[["1", "2", "3"], ["2", "3", "4"]],
    )
    with pytest.raises(NonlinearModelComparisonInputError, match="exactly one X"):
        compute_nonlinear_model_comparison(two_x, comparison_params())


@settings(max_examples=8, deadline=None)
@given(st.data())
def test_row_order_does_not_change_fit_statistics(data: st.DataObject) -> None:
    rows = linear_rows(6)
    shuffled = data.draw(st.permutations(rows))
    first = compute_nonlinear_model_comparison(
        make_input(rows),
        comparison_params(
            model_a=linear_spec(fixed_values={"Intercept": 0.0}),
            model_b=linear_spec(),
            nested="a_in_b",
        ),
    ).y_results[0]
    second = compute_nonlinear_model_comparison(
        make_input(shuffled),
        comparison_params(
            model_a=linear_spec(fixed_values={"Intercept": 0.0}),
            model_b=linear_spec(),
            nested="a_in_b",
        ),
    ).y_results[0]
    assert second.model_a.rss == pytest.approx(first.model_a.rss, rel=1e-5)
    assert second.model_b.rss == pytest.approx(first.model_b.rss, rel=1e-5)
    assert second.model_a.aicc == pytest.approx(first.model_a.aicc, rel=1e-5)
    assert second.extra_sum_of_squares_f.f == pytest.approx(
        first.extra_sum_of_squares_f.f, rel=1e-4
    )
