from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from app.stats.nonlinear_model_comparison_global import (
    compute_global_nonlinear_model_comparison,
)
from app.stats.nonlinear_model_comparison_global_models import (
    GlobalNonlinearModelComparisonInputError,
    GlobalNonlinearModelComparisonParams,
    GlobalNonlinearModelSpec,
    global_fitted_parameter_count,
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
    columns.extend({"title": title, "role": "y"} for title in (y_titles or ["Y1", "Y2"]))
    return NonlinearRegressionInput(
        table_id=1,
        table_name="Test",
        kind=kind,
        columns=columns,
        rows=rows,
    )


def global_spec(**overrides: object) -> GlobalNonlinearModelSpec:
    values: dict[str, object] = {
        "equation": "linear",
        "shared_parameters": ["Slope"],
    }
    values.update(overrides)
    return GlobalNonlinearModelSpec(**values)  # type: ignore[arg-type]


def global_params(**overrides: object) -> GlobalNonlinearModelComparisonParams:
    values: dict[str, object] = {
        "model_a": global_spec(fixed_values={"Intercept": 0.0}),
        "model_b": global_spec(),
        "nested": "a_in_b",
    }
    values.update(overrides)
    return GlobalNonlinearModelComparisonParams(**values)  # type: ignore[arg-type]


def linear_rows(count: int = 8) -> list[list[str | None]]:
    rows: list[list[str | None]] = []
    for x in range(1, count + 1):
        y1 = 2.0 + 3.0 * x + (0.2 if x % 2 else -0.2)
        y2 = 4.0 + 2.0 * x + (0.15 if x % 2 else -0.15)
        rows.append([str(x), str(y1), str(y2)])
    return rows


def test_global_spec_and_params_validation() -> None:
    with pytest.raises(ValidationError):
        GlobalNonlinearModelSpec(equation="linear")  # type: ignore[call-arg]
    with pytest.raises(ValidationError, match="Unknown shared"):
        global_spec(shared_parameters=["Bad"])
    with pytest.raises(ValidationError, match="Fixed parameters cannot be shared"):
        global_spec(shared_parameters=["Slope"], fixed_values={"Slope": 2.0})
    with pytest.raises(ValidationError, match="Unknown fixed"):
        global_spec(fixed_values={"Bad": 1.0})
    with pytest.raises(ValidationError, match="Unknown bound"):
        global_spec(bounds={"Bad": {"lower": 1.0}})
    with pytest.raises(ValidationError, match="name every free parameter"):
        global_spec(initial_values={"Slope": 2.0})
    with pytest.raises(ValidationError, match="duplicates"):
        global_spec(shared_parameters=["Slope", "Slope"])
    with pytest.raises(ValidationError):
        global_params(weight_by="bad")
    with pytest.raises(ValidationError):
        global_params(confidence_level=1.0)
    with pytest.raises(ValidationError):
        global_params(alpha=0.0)

    spec = global_spec(shared_parameters=["Slope"])
    assert global_fitted_parameter_count(spec, 2) == 3
    assert global_fitted_parameter_count(spec, 3) == 4
    all_shared = global_spec(shared_parameters=["Intercept", "Slope"])
    assert global_fitted_parameter_count(all_shared, 2) == 2
    separate = global_spec(shared_parameters=[])
    assert global_fitted_parameter_count(separate, 2) == 4


def test_compute_shared_global_comparison_reports_models_and_tests() -> None:
    data = make_input(linear_rows())
    params = global_params(
        model_a=global_spec(fixed_values={"Intercept": 0.0}),
        model_b=global_spec(),
        nested="a_in_b",
    )
    result = compute_global_nonlinear_model_comparison(data, params)
    assert result.table_name == "Test"
    assert result.x_column_title == "X"
    assert result.x_column_index == 0
    assert result.model_a.available is True
    assert result.model_b.available is True
    assert result.model_a.fitted_parameter_count == 1
    assert result.model_b.fitted_parameter_count == 3
    assert result.model_a.n == 16 and result.model_b.n == 16
    assert result.model_a.residual_degrees_of_freedom == 15
    assert result.model_b.residual_degrees_of_freedom == 13
    assert [p.name for p in result.model_a.parameters] == ["Intercept", "Slope"]
    assert result.model_a.parameters[0].fixed is True
    assert [yr.title for yr in result.model_a.y_results] == ["Y1", "Y2"]
    assert [yr.column_index for yr in result.model_b.y_results] == [1, 2]
    assert [p.name for p in result.model_b.parameters] == ["Slope"]
    assert [p.name for p in result.model_b.y_results[0].parameters] == ["Intercept"]
    assert result.model_a.rss is not None and result.model_b.rss is not None
    assert result.model_a.rss >= result.model_b.rss
    assert result.model_a.aic is not None and result.model_a.aicc is not None
    assert result.aicc_comparison.available is True
    assert result.aicc_comparison.preferred in {"a", "b", "tie"}
    assert result.extra_sum_of_squares_f.available is True
    assert result.extra_sum_of_squares_f.df_numerator == 2
    assert result.extra_sum_of_squares_f.df_denominator == 13
    names = {check.name for check in result.checks}
    assert {
        "Y1 (model A): residual normality",
        "Y1 (model A): residual independence",
        "Y2 (model B): residual normality",
        "model A: pooled residuals normality",
        "model B: pooled residuals normality",
    } <= names
    assert "Global comparison" in result.summary
    json.dumps(result.model_dump(), allow_nan=False)


def test_nested_parameter_count_validation_raises_input_error() -> None:
    with pytest.raises(GlobalNonlinearModelComparisonInputError, match="fewer fitted parameters"):
        compute_global_nonlinear_model_comparison(
            make_input(linear_rows()),
            global_params(
                model_a=global_spec(shared_parameters=["Slope"]),
                model_b=global_spec(shared_parameters=["Intercept", "Slope"]),
                nested="a_in_b",
            ),
        )
    with pytest.raises(GlobalNonlinearModelComparisonInputError, match="fewer fitted parameters"):
        compute_global_nonlinear_model_comparison(
            make_input(linear_rows()),
            global_params(
                model_a=global_spec(shared_parameters=["Intercept", "Slope"]),
                model_b=global_spec(shared_parameters=["Slope"]),
                nested="b_in_a",
            ),
        )


def test_non_nested_global_comparison_skips_f_test() -> None:
    result = compute_global_nonlinear_model_comparison(
        make_input(linear_rows()),
        global_params(
            model_a=global_spec(shared_parameters=["Slope"]),
            model_b=GlobalNonlinearModelSpec(
                equation="exponential_growth",
                shared_parameters=["Y0", "k"],
                initial_values={"Y0": 1.0, "k": 0.2},
            ),
            nested="none",
        ),
    )
    assert result.aicc_comparison.available is True
    assert result.extra_sum_of_squares_f.available is False
    assert result.extra_sum_of_squares_f.note is not None


def test_weighted_global_comparison_excludes_invalid_rows_and_counts() -> None:
    rows = linear_rows() + [["9", "0", "20"]]
    result = compute_global_nonlinear_model_comparison(
        make_input(rows),
        global_params(weight_by="inverse_y_squared"),
    )
    assert result.model_a.n == 17
    assert result.model_a.y_results[0].weighted_out_pairs == 1
    assert result.model_a.y_results[1].weighted_out_pairs == 0
    assert result.model_a.note is not None and "excluded" in result.model_a.note
    assert result.extra_sum_of_squares_f.available is True


def test_one_model_failure_marks_comparison_unavailable() -> None:
    result = compute_global_nonlinear_model_comparison(
        make_input(linear_rows()),
        global_params(
            model_a=global_spec(fixed_values={"Intercept": 0.0}),
            model_b=global_spec(
                shared_parameters=[],
                bounds={"Slope": {"lower": 0.01, "upper": 0.1}},
            ),
            nested="none",
        ),
    )
    assert result.model_a.available is True
    assert result.model_b.available is False
    assert result.model_b.note is not None
    assert result.aicc_comparison.available is False
    assert result.extra_sum_of_squares_f.available is False
    assert "not available" in result.summary


def test_invalid_table_input_raises_input_error() -> None:
    with pytest.raises(GlobalNonlinearModelComparisonInputError, match="XY tables"):
        compute_global_nonlinear_model_comparison(
            make_input([["1", "2", "3"]], kind="column"), global_params()
        )
    one_y = make_input([["1", "2"]], y_titles=["Y1"])
    with pytest.raises(GlobalNonlinearModelComparisonInputError, match="at least two Y"):
        compute_global_nonlinear_model_comparison(one_y, global_params())
    two_x = NonlinearRegressionInput(
        table_id=1,
        table_name="Test",
        kind="xy",
        columns=[
            {"title": "X1", "role": "x"},
            {"title": "X2", "role": "x"},
            {"title": "Y1", "role": "y"},
            {"title": "Y2", "role": "y"},
        ],
        rows=[["1", "2", "3", "4"], ["2", "3", "4", "5"]],
    )
    with pytest.raises(GlobalNonlinearModelComparisonInputError, match="exactly one X"):
        compute_global_nonlinear_model_comparison(two_x, global_params())


def test_bounds_and_fixed_values_are_echoed_and_apply_to_all_copies() -> None:
    result = compute_global_nonlinear_model_comparison(
        make_input(linear_rows()),
        global_params(
            model_a=global_spec(
                initial_values={"Intercept": 0.0, "Slope": 3.0},
                bounds={"Slope": {"lower": 2.5, "upper": 3.5}},
            ),
            model_b=global_spec(
                fixed_values={"Intercept": 0.0},
                initial_values={"Slope": 2.5},
            ),
            nested="b_in_a",
        ),
    )
    assert result.model_a.initial_values == {"Slope": 3.0}
    assert result.model_a.y_results[0].initial_values == {"Intercept": 0.0}
    assert result.model_b.initial_values == {"Intercept": 0.0, "Slope": 2.5}
    assert result.extra_sum_of_squares_f.available is True
