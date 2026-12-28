from __future__ import annotations

import json
import math

import pytest

from app.stats.logistic_regression import compute_logistic_regression
from app.stats.logistic_regression_models import (
    LogisticRegressionColumn,
    LogisticRegressionInput,
    LogisticRegressionInputError,
    LogisticRegressionParams,
    LogisticRegressionReferenceLevel,
)

ROWS: list[list[str | None]] = [
    ["1", "B", "3.4"],
    ["1", "C", "5.7"],
    ["1", "A", "6.8"],
    ["0", "C", "3.9"],
    ["0", "C", "3.6"],
    ["0", "B", "7.2"],
    ["1", "A", "5.1"],
    ["1", "A", "3.9"],
    ["1", "B", "5.5"],
    ["0", "C", "4.1"],
    ["0", "B", "7.4"],
    ["0", "C", "2.2"],
    ["1", "A", "7.9"],
    ["0", "C", "5.5"],
    ["1", "A", "7.9"],
    ["0", "B", "4.8"],
    ["0", "C", "7.5"],
    ["1", "B", "4.1"],
    ["0", "C", "7.3"],
    ["0", "B", "6.7"],
    ["0", "C", "4.1"],
    ["0", "A", "5.9"],
    ["1", "A", "2.2"],
    ["1", "C", "5.3"],
    ["0", "C", "2.4"],
    ["1", "B", "6.5"],
    ["0", "A", "4.5"],
    ["0", "B", "6.7"],
    ["1", "B", "7.9"],
    ["0", "A", "2.6"],
    ["0", "B", "2.7"],
    ["0", "C", "5.9"],
    ["0", "A", "2.3"],
    ["0", "C", "5"],
    ["0", "C", "4.6"],
    ["1", "A", "4.2"],
]


def make_input(
    rows: list[list[str | None]] | None = None,
    columns: list[LogisticRegressionColumn] | None = None,
    kind: str = "multiple_variables",
) -> LogisticRegressionInput:
    return LogisticRegressionInput(
        table_id=7,
        table_name="Patient data",
        kind=kind,
        columns=columns
        or [
            LogisticRegressionColumn(title="Outcome", role="value"),
            LogisticRegressionColumn(title="Group", role="value"),
            LogisticRegressionColumn(title="Dose", role="value"),
        ],
        rows=ROWS if rows is None else rows,
    )


def make_params(**overrides: object) -> LogisticRegressionParams:
    values: dict[str, object] = {
        "outcome_column": 0,
        "predictor_columns": [1, 2],
        "reference_levels": [
            LogisticRegressionReferenceLevel(column_index=0, level="0"),
            LogisticRegressionReferenceLevel(column_index=1, level="B"),
        ],
        "confidence_level": 0.95,
        "alpha": 0.05,
    }
    values.update(overrides)
    return LogisticRegressionParams(**values)


def test_encoding_reference_levels_and_result_fields() -> None:
    result = compute_logistic_regression(make_input(), make_params())
    assert result.available is True
    assert result.note is None
    assert result.n_rows_used == 36
    assert result.n_rows_excluded == 0
    assert result.n_events == 14
    assert result.n_non_events == 22
    assert result.outcome is not None
    assert result.outcome.levels == ["0", "1"]
    assert result.outcome.reference_level == "0"
    assert result.outcome.event_level == "1"
    assert [(p.column_index, p.coding, p.levels, p.reference_level) for p in result.predictors] == [
        (1, "categorical", ["A", "B", "C"], "B"),
        (2, "numeric", [], None),
    ]
    assert [c.term for c in result.coefficients] == [
        "Intercept",
        "Group: A vs B",
        "Group: C vs B",
        "Dose",
    ]
    assert [c.column_index for c in result.coefficients] == [None, 1, 1, 2]
    assert [c.level for c in result.coefficients] == [None, "A", "C", None]
    assert [c.reference_level for c in result.coefficients] == [None, "B", "B", None]
    assert result.residual_degrees_of_freedom == 32
    for coefficient in result.coefficients:
        assert coefficient.standard_error > 0
        assert coefficient.odds_ratio == pytest.approx(math.exp(coefficient.estimate))
        assert coefficient.or_ci_lower == pytest.approx(math.exp(coefficient.ci_lower))
        assert coefficient.or_ci_upper == pytest.approx(math.exp(coefficient.ci_upper))
        assert coefficient.ci_lower < coefficient.estimate < coefficient.ci_upper
        assert 0.0 <= coefficient.p_value <= 1.0
    assert result.log_likelihood is not None and result.log_likelihood < 0
    assert result.null_log_likelihood is not None and result.null_log_likelihood < 0
    assert result.null_deviance == pytest.approx(-2.0 * result.null_log_likelihood)
    assert result.residual_deviance == pytest.approx(-2.0 * result.log_likelihood)
    assert result.aic is not None and result.aic == pytest.approx(
        -2.0 * result.log_likelihood + 8.0
    )
    assert result.mcfadden_r2 is not None
    assert result.overall.df == 3
    assert result.overall.statistic is not None
    assert result.overall.p_value is not None
    checks = {check.name: check for check in result.checks}
    assert set(checks) == {
        "Complete observations",
        "Binary outcome",
        "Outcome classes observed",
        "Reference levels",
        "Events per predictor coefficient",
        "Convergence and separation",
        "Independent observations",
    }
    assert checks["Complete observations"].status == "passed"
    assert "Group = B" in checks["Reference levels"].detail
    assert "alpha = 0.05" in result.summary
    assert "Logistic regression" in result.summary
    json.dumps(result.model_dump(), allow_nan=False)


def test_numeric_text_whitespace_and_mixed_column_detection() -> None:
    spaced_rows = [[row[0], row[1], f" {row[2]} " if row[2] is not None else None] for row in ROWS]
    result = compute_logistic_regression(make_input(spaced_rows), make_params())
    assert result.available is True
    assert result.predictors[1].coding == "numeric"

    mixed_rows = [list(row) for row in ROWS]
    mixed_rows[0][2] = "high"
    with pytest.raises(
        LogisticRegressionInputError, match="Categorical predictor 'Dose' needs an explicit"
    ):
        compute_logistic_regression(make_input(mixed_rows), make_params())


def test_missing_rows_and_alpha_change_checks_and_summary() -> None:
    rows = [list(row) for row in ROWS]
    rows[0][0] = None
    rows[1][1] = ""
    rows[2][2] = None
    low = compute_logistic_regression(make_input(rows), make_params(alpha=0.05))
    high = compute_logistic_regression(make_input(rows), make_params(alpha=0.01))
    assert low.n_rows_used == 33
    assert low.n_rows_excluded == 3
    checks = {check.name: check for check in low.checks}
    assert checks["Complete observations"].status == "warning"
    assert "3 row(s)" in checks["Complete observations"].detail
    assert checks["Events per predictor coefficient"].status == "warning"
    assert "below 10" in checks["Events per predictor coefficient"].detail
    assert low.params.alpha == 0.05
    assert high.params.alpha == 0.01
    assert "at alpha = 0.05" in low.summary
    assert "at alpha = 0.01" in high.summary
    assert "is statistically significant" in low.summary
    assert "is not statistically significant" in high.summary


def test_confidence_level_changes_intervals_only() -> None:
    narrow = compute_logistic_regression(make_input(), make_params(confidence_level=0.8))
    wide = compute_logistic_regression(make_input(), make_params(confidence_level=0.99))
    assert len(narrow.coefficients) == len(wide.coefficients)
    for narrow_coef, wide_coef in zip(narrow.coefficients, wide.coefficients, strict=True):
        assert narrow_coef.estimate == pytest.approx(wide_coef.estimate)
        assert narrow_coef.standard_error == pytest.approx(wide_coef.standard_error)
        assert (wide_coef.ci_upper - wide_coef.ci_lower) > (
            narrow_coef.ci_upper - narrow_coef.ci_lower
        )


def test_rejects_invalid_selection_and_reference_options() -> None:
    with pytest.raises(LogisticRegressionInputError, match="Multiple variables"):
        compute_logistic_regression(make_input(kind="column"), make_params())
    bad_role = make_input()
    bad_role.columns[1] = LogisticRegressionColumn(title="Group", role="label")
    with pytest.raises(LogisticRegressionInputError, match="only allow value columns"):
        compute_logistic_regression(bad_role, make_params())
    with pytest.raises(LogisticRegressionInputError, match="Outcome column index"):
        compute_logistic_regression(make_input(), make_params(outcome_column=5))
    with pytest.raises(LogisticRegressionInputError, match="Predictor column index"):
        compute_logistic_regression(make_input(), make_params(predictor_columns=[7]))
    with pytest.raises(LogisticRegressionInputError, match="cannot repeat"):
        compute_logistic_regression(make_input(), make_params(predictor_columns=[2, 2]))
    with pytest.raises(LogisticRegressionInputError, match="cannot also be a predictor"):
        compute_logistic_regression(make_input(), make_params(predictor_columns=[0, 2]))

    base_references = make_params().reference_levels
    with pytest.raises(LogisticRegressionInputError, match="unused column"):
        compute_logistic_regression(
            make_input(),
            make_params(predictor_columns=[2]),
        )
    with pytest.raises(LogisticRegressionInputError, match="more than one reference"):
        compute_logistic_regression(
            make_input(),
            make_params(
                reference_levels=[
                    *base_references,
                    LogisticRegressionReferenceLevel(column_index=1, level="A"),
                ]
            ),
        )
    with pytest.raises(LogisticRegressionInputError, match="Outcome column 'Outcome' needs"):
        compute_logistic_regression(
            make_input(),
            make_params(
                reference_levels=[LogisticRegressionReferenceLevel(column_index=1, level="B")]
            ),
        )
    with pytest.raises(LogisticRegressionInputError, match="is not in the data levels"):
        compute_logistic_regression(
            make_input(),
            make_params(
                reference_levels=[
                    LogisticRegressionReferenceLevel(column_index=0, level="9"),
                    LogisticRegressionReferenceLevel(column_index=1, level="B"),
                ]
            ),
        )
    with pytest.raises(
        LogisticRegressionInputError, match="Categorical predictor 'Group' needs an explicit"
    ):
        compute_logistic_regression(
            make_input(),
            make_params(
                reference_levels=[LogisticRegressionReferenceLevel(column_index=0, level="0")]
            ),
        )
    with pytest.raises(LogisticRegressionInputError, match="is not in the data levels"):
        compute_logistic_regression(
            make_input(),
            make_params(
                reference_levels=[
                    LogisticRegressionReferenceLevel(column_index=0, level="0"),
                    LogisticRegressionReferenceLevel(column_index=1, level="Z"),
                ]
            ),
        )
    with pytest.raises(LogisticRegressionInputError, match="is numeric; do not choose"):
        compute_logistic_regression(
            make_input(),
            make_params(
                reference_levels=[
                    *base_references,
                    LogisticRegressionReferenceLevel(column_index=2, level="3.4"),
                ]
            ),
        )
    with pytest.raises(LogisticRegressionInputError, match="Reference levels cannot be blank"):
        compute_logistic_regression(
            make_input(),
            make_params(
                reference_levels=[
                    LogisticRegressionReferenceLevel(column_index=0, level="0"),
                    LogisticRegressionReferenceLevel(column_index=1, level="  "),
                ]
            ),
        )

    three_level_rows = [list(row) for row in ROWS]
    three_level_rows[0][0] = "2"
    three_level_rows[1][0] = "2"
    with pytest.raises(LogisticRegressionInputError, match="exactly two levels"):
        compute_logistic_regression(make_input(three_level_rows), make_params())

    empty_rows = [[None, "A", "3.1"], ["", "B", "4.2"]]
    with pytest.raises(LogisticRegressionInputError, match="No rows have complete values"):
        compute_logistic_regression(make_input(empty_rows), make_params())


def test_unavailable_cases_return_notes_and_checks() -> None:
    too_few_rows = [ROWS[0], ROWS[3], ROWS[4]]
    too_few = compute_logistic_regression(make_input(too_few_rows), make_params())
    assert too_few.available is False
    assert too_few.note is not None and "complete rows are required" in too_few.note
    assert "found 3" in too_few.note
    assert too_few.coefficients == []
    assert too_few.overall.statistic is None
    assert "not available" in too_few.summary

    constant_rows = [["0", "A", "3.1"], ["1", "A", "4.2"]] * 6
    constant = compute_logistic_regression(
        make_input(constant_rows),
        make_params(
            predictor_columns=[1],
            reference_levels=[
                LogisticRegressionReferenceLevel(column_index=0, level="0"),
                LogisticRegressionReferenceLevel(column_index=1, level="A"),
            ],
        ),
    )
    assert constant.available is False
    assert constant.note is not None and "at least two levels" in constant.note

    collinear_rows = [
        ["0", "1", "2"],
        ["0", "2", "4"],
        ["1", "3", "6"],
        ["0", "4", "8"],
        ["1", "5", "10"],
        ["0", "6", "12"],
        ["1", "7", "14"],
        ["0", "8", "16"],
        ["1", "9", "18"],
        ["0", "10", "20"],
        ["1", "11", "22"],
        ["0", "12", "24"],
    ]
    columns = [
        LogisticRegressionColumn(title="Outcome", role="value"),
        LogisticRegressionColumn(title="X1", role="value"),
        LogisticRegressionColumn(title="X2", role="value"),
    ]
    collinear = compute_logistic_regression(
        make_input(collinear_rows, columns, kind="multiple_variables"),
        LogisticRegressionParams(
            outcome_column=0,
            predictor_columns=[1, 2],
            reference_levels=[LogisticRegressionReferenceLevel(column_index=0, level="0")],
        ),
    )
    assert collinear.available is False
    assert collinear.note is not None and "collinear" in collinear.note
    checks = {check.name: check for check in collinear.checks}
    assert checks["Convergence and separation"].status == "warning"
    assert "collinear" in checks["Convergence and separation"].detail

    separation_rows = [["0" if i < 10 else "1", str(i)] for i in range(20)]
    separation = compute_logistic_regression(
        make_input(
            separation_rows,
            [
                LogisticRegressionColumn(title="Outcome", role="value"),
                LogisticRegressionColumn(title="Value", role="value"),
            ],
        ),
        LogisticRegressionParams(
            outcome_column=0,
            predictor_columns=[1],
            reference_levels=[LogisticRegressionReferenceLevel(column_index=0, level="0")],
        ),
    )
    assert separation.available is False
    assert separation.note is not None and "separation" in separation.note
    json.dumps(separation.model_dump(), allow_nan=False)


def test_fit_returns_unavailable_for_non_finite_input() -> None:
    import numpy as np

    from app.stats.logistic_regression_fit import fit_logistic

    design = np.array([[1.0, 2.0], [3.0, float("nan")], [5.0, 6.0], [7.0, 8.0]])
    response = np.array([0, 1, 0, 1])
    fit = fit_logistic(design, response)
    assert fit.available is False


def test_fit_returns_unavailable_for_collinear_input() -> None:
    import numpy as np

    from app.stats.logistic_regression_fit import fit_logistic

    design = np.array([[1.0, 2.0], [3.0, 6.0], [5.0, 10.0], [7.0, 14.0], [9.0, 18.0]])
    response = np.array([0, 1, 0, 1, 0])
    fit = fit_logistic(design, response)
    assert fit.available is False
    assert fit.note is not None and "collinear" in fit.note
