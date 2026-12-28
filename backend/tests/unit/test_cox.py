from __future__ import annotations

import json
import math

import pytest

from app.stats.cox import (
    CoxColumn,
    CoxInput,
    CoxInputError,
    CoxParams,
    compute_cox,
)
from app.stats.cox_fit import CoxFitError, fit_cox
from app.stats.survival import SurvivalColumn, SurvivalInput, SurvivalParams, compute_survival


def _columns(
    *extra: tuple[str, str],
) -> list[CoxColumn]:
    return [
        CoxColumn(title="Time", role="time"),
        CoxColumn(title="Event", role="event"),
        *(CoxColumn(title=title, role=role) for title, role in extra),
    ]


def _input(
    rows: list[list[str | None]],
    *,
    columns: list[CoxColumn] | None = None,
    kind: str = "survival",
) -> CoxInput:
    return CoxInput(
        table_id=11,
        table_name="Cox times",
        kind=kind,
        columns=columns if columns is not None else _columns(("Group", "group")),
        rows=rows,
    )


GROUP_ROWS = [
    ["1", "1", "A"],
    ["2", "1", "B"],
    ["3", "0", "A"],
    ["4", "1", "B"],
    ["5", "1", "A"],
    ["6", "1", "B"],
    ["7", "0", "A"],
    ["8", "1", "B"],
    ["9", "1", "A"],
    ["10", "0", "B"],
    ["11", "1", "A"],
    ["12", "1", "B"],
    ["13", "1", "A"],
    ["14", "0", "B"],
    ["15", "1", "A"],
    ["16", "1", "B"],
]


def test_cox_group_only_matches_reference_and_reports_ph_test() -> None:
    result = compute_cox(_input(GROUP_ROWS), CoxParams())
    assert result.available is True
    assert result.n_subjects == 16
    assert result.n_events == 12
    assert result.n_excluded == 0
    assert result.params.ties == "efron"
    assert result.predictors[0].column == "Group"
    assert result.predictors[0].coding == "categorical"
    assert result.predictors[0].levels == ["A", "B"]
    assert result.predictors[0].reference_level == "A"
    assert len(result.coefficients) == 1
    coefficient = result.coefficients[0]
    assert coefficient.term == "Group: B vs A"
    assert coefficient.coefficient == pytest.approx(-0.282747849334543)
    assert coefficient.hazard_ratio == pytest.approx(math.exp(coefficient.coefficient))
    assert coefficient.p_value == pytest.approx(
        2 * (1 - 0.5 * (1 + math.erf(abs(coefficient.z) / math.sqrt(2))))
    )
    assert result.overall.statistic == pytest.approx(0.21829452759842383)
    assert result.overall.df == 1
    assert result.ph_test.available is True
    assert result.ph_test.terms[0].term == "Group"
    assert result.ph_test.terms[0].statistic == pytest.approx(1.026882474169953)
    assert result.ph_test.global_statistic == pytest.approx(1.026882474169953)
    assert result.ph_test.global_df == 1
    assert "Cox proportional-hazards" in result.summary
    assert "proportional-hazards test" in result.summary
    assert any(check.name == "Proportional hazards" for check in result.checks)


def test_cox_ties_differ_on_tied_events_and_confidence_level_changes_only_intervals() -> None:
    rows = [
        ["1", "1", "A", "45"],
        ["2", "1", "B", "52"],
        ["2", "1", "A", "58"],
        ["3", "0", "B", "63"],
        ["3", "1", "A", "49"],
        ["3", "1", "B", "67"],
        ["4", "1", "A", "55"],
        ["5", "1", "B", "71"],
        ["5", "0", "A", "60"],
        ["6", "1", "B", "48"],
        ["7", "1", "A", "64"],
        ["8", "1", "B", "53"],
        ["8", "1", "A", "69"],
        ["9", "0", "B", "57"],
        ["10", "1", "A", "62"],
        ["11", "1", "B", "74"],
    ]
    columns = _columns(("Group", "group"), ("Age", "covariate"))
    efron = compute_cox(_input(rows, columns=columns), CoxParams(ties="efron"))
    breslow = compute_cox(_input(rows, columns=columns), CoxParams(ties="breslow"))
    assert efron.available and breslow.available
    assert efron.coefficients[0].coefficient != pytest.approx(breslow.coefficients[0].coefficient)
    assert efron.log_likelihood != pytest.approx(breslow.log_likelihood)
    narrow = compute_cox(
        _input(rows, columns=columns),
        CoxParams(alpha=0.01, confidence_level=0.90),
    )
    assert narrow.available
    assert narrow.coefficients[0].coefficient == pytest.approx(efron.coefficients[0].coefficient)
    assert narrow.coefficients[0].ci_lower > efron.coefficients[0].ci_lower
    assert narrow.coefficients[0].ci_upper < efron.coefficients[0].ci_upper
    assert "alpha = 0.01" in narrow.summary


def test_cox_covariate_coding_missing_rows_group_blanks_and_reference_levels() -> None:
    rows = [
        ["1", "1", "A", "Low", "50"],
        ["2", "1", "B", "High", "60"],
        ["3", "0", "A", "Low", ""],
        ["4", "1", "B", "High", "70"],
        ["5", "1", "", "High", "55"],
        ["6", "0", "", "Low", "65"],
        ["7", "1", "A", "High", "45"],
        ["8", "1", "B", "Low", "75"],
    ]
    columns = _columns(
        ("Group", "group"),
        ("Stage", "covariate"),
        ("Age", "covariate"),
    )
    result = compute_cox(_input(rows, columns=columns), CoxParams())
    assert result.available is True
    assert result.n_subjects == 7
    assert result.n_events == 6
    assert result.n_excluded == 1
    assert any("missing covariate" in note for note in result.notes)
    assert result.predictors[0].levels == ["A", "B", "All"]
    assert result.predictors[0].reference_level == "A"
    assert result.predictors[1].coding == "categorical"
    assert result.predictors[1].levels == ["Low", "High"]
    assert result.predictors[1].reference_level == "Low"
    assert result.predictors[2].coding == "numeric"
    assert [c.term for c in result.coefficients] == [
        "Group: B vs A",
        "Group: All vs A",
        "Stage: High vs Low",
        "Age",
    ]
    assert result.coefficients[1].role == "group"
    assert result.coefficients[2].level == "High"
    assert result.coefficients[2].reference_level == "Low"
    assert result.coefficients[3].level is None


def test_cox_numeric_covariate_shift_and_scale_invariance() -> None:
    rows = [
        ["1", "1", "A", "50"],
        ["2", "1", "B", "55"],
        ["3", "0", "A", "60"],
        ["4", "1", "B", "65"],
        ["5", "1", "A", "70"],
        ["6", "1", "B", "45"],
        ["7", "0", "A", "52"],
        ["8", "1", "B", "58"],
        ["9", "1", "A", "63"],
        ["10", "0", "B", "68"],
    ]
    columns = _columns(("Group", "group"), ("Age", "covariate"))
    base = compute_cox(_input(rows, columns=columns), CoxParams())
    shifted = compute_cox(
        _input(
            [[row[0], row[1], row[2], str(float(row[3]) + 10.0)] for row in rows], columns=columns
        ),
        CoxParams(),
    )
    scaled = compute_cox(
        _input(
            [[row[0], row[1], row[2], str(float(row[3]) * 10.0)] for row in rows], columns=columns
        ),
        CoxParams(),
    )
    assert base.available and shifted.available and scaled.available
    assert shifted.coefficients[1].coefficient == pytest.approx(base.coefficients[1].coefficient)
    assert scaled.coefficients[1].coefficient == pytest.approx(
        base.coefficients[1].coefficient / 10.0
    )
    assert shifted.coefficients[1].hazard_ratio == pytest.approx(base.coefficients[1].hazard_ratio)
    assert base.ph_test.global_statistic == pytest.approx(shifted.ph_test.global_statistic)
    assert base.ph_test.global_statistic == pytest.approx(scaled.ph_test.global_statistic)


def test_cox_time_zero_and_missing_time_event_are_noted() -> None:
    rows = [
        ["0", "1", "A"],
        ["1", "1", "A"],
        ["", "", "A"],
        ["2", "0", "B"],
        ["3", "1", "B"],
        ["4", "1", "B"],
        ["5", "0", "A"],
        ["6", "1", "A"],
    ]
    result = compute_cox(_input(rows), CoxParams())
    assert result.available is True
    assert result.n_subjects == 6
    assert result.n_events == 4
    assert result.n_excluded == 2
    assert any("time 0" in note for note in result.notes)
    assert any("missing time or event" in note for note in result.notes)


def test_cox_unavailable_cases() -> None:
    no_predictors = compute_cox(
        _input([["1", "1"], ["2", "0"], ["3", "1"]], columns=_columns()),
        CoxParams(),
    )
    assert no_predictors.available is False
    assert no_predictors.note == "Cox regression needs at least one group or covariate column."
    assert no_predictors.ph_test.note == "The proportional-hazards test needs a fitted Cox model."

    no_events = compute_cox(
        _input([["1", "0", "A"], ["2", "0", "B"], ["3", "0", "A"]]),
        CoxParams(),
    )
    assert no_events.available is False
    assert no_events.note == "Cox regression needs at least one event."
    assert no_events.n_events == 0

    one_level = compute_cox(
        _input([["1", "1", "A"], ["2", "0", "A"], ["3", "1", "A"]]),
        CoxParams(),
    )
    assert one_level.available is False
    assert one_level.note == (
        "Cox regression needs each categorical predictor to have at least two levels."
    )

    constant = compute_cox(
        _input(
            [["1", "1", "60"], ["2", "1", "60"], ["3", "0", "60"], ["4", "1", "60"]],
            columns=_columns(("Age", "covariate")),
        ),
        CoxParams(),
    )
    assert constant.available is False
    assert constant.note == "Cox regression could not be computed for these data."
    assert constant.predictors[0].coding == "numeric"


def test_cox_input_and_param_errors_and_json_safety() -> None:
    with pytest.raises(CoxInputError, match="Survival tables"):
        compute_cox(_input(GROUP_ROWS, kind="column"), CoxParams())
    bad_columns = [
        [CoxColumn(title="Event", role="event"), CoxColumn(title="Time", role="time")],
        [
            CoxColumn(title="Time", role="time"),
            CoxColumn(title="Event", role="event"),
            CoxColumn(title="Extra", role="value"),
        ],
        [
            CoxColumn(title="Time", role="time"),
            CoxColumn(title="Event", role="event"),
            CoxColumn(title="Group", role="group"),
            CoxColumn(title="Group 2", role="group"),
        ],
    ]
    for columns in bad_columns:
        with pytest.raises(CoxInputError, match="Survival tables"):
            compute_cox(_input([["1", "1", "A"]], columns=columns), CoxParams())
    for time_text in ("-1", "abc", "nan"):
        with pytest.raises(CoxInputError, match="non-negative number"):
            compute_cox(_input([[time_text, "1", "A"]]), CoxParams())
    for event_text in ("2", "-1", "yes"):
        with pytest.raises(CoxInputError, match="0 \\(censored\\) or 1 \\(event\\)"):
            compute_cox(_input([["1", event_text, "A"]]), CoxParams())
    for kwargs in (
        {"alpha": 0.0},
        {"alpha": 1.0},
        {"confidence_level": 0.0},
        {"confidence_level": 1.0},
        {"ties": "exact"},
    ):
        with pytest.raises(ValueError):
            CoxParams(**kwargs)

    result = compute_cox(
        _input(
            [["1e-200", "1", "A", "50"], ["2e-200", "1", "B", "60"], ["3e-200", "0", "A", "55"]],
            columns=_columns(("Group", "group"), ("Age", "covariate")),
        ),
        CoxParams(),
    )
    dumped = json.dumps(result.model_dump(), allow_nan=False)
    assert "NaN" not in dumped and "Infinity" not in dumped


def test_near_collinear_covariates_keep_finite_standard_errors() -> None:
    rows = [
        ["1", "1", "50", "49.99"],
        ["2", "1", "55", "55.01"],
        ["3", "0", "60", "59.99"],
        ["4", "1", "65", "65.01"],
        ["5", "1", "70", "69.99"],
        ["6", "1", "45", "45.01"],
        ["7", "0", "52", "51.99"],
        ["8", "1", "58", "58.01"],
        ["9", "1", "63", "62.99"],
        ["10", "0", "68", "68.01"],
        ["11", "1", "72", "71.99"],
        ["12", "1", "48", "48.01"],
        ["13", "1", "54", "53.99"],
        ["14", "0", "61", "61.01"],
        ["15", "1", "67", "66.99"],
        ["16", "1", "75", "75.01"],
    ]
    columns = _columns(("Age", "covariate"), ("Age2", "covariate"))
    result = compute_cox(_input(rows, columns=columns), CoxParams())
    assert result.available is True
    assert len(result.coefficients) == 2
    for coefficient in result.coefficients:
        assert math.isfinite(coefficient.standard_error)
        assert coefficient.standard_error > 0.0
        assert math.isfinite(coefficient.ci_upper)


def test_survival_analysis_ignores_covariate_columns() -> None:
    columns = [
        SurvivalColumn(title="Time", role="time"),
        SurvivalColumn(title="Event", role="event"),
        SurvivalColumn(title="Group", role="group"),
        SurvivalColumn(title="Age", role="covariate"),
    ]
    rows = [
        ["1", "1", "A", "50"],
        ["2", "1", "A", ""],
        ["3", "0", "A", "text"],
        ["1", "1", "B", "60"],
        ["2", "1", "B", "61"],
        ["4", "0", "B", "62"],
    ]
    result = compute_survival(
        SurvivalInput(
            table_id=3,
            table_name="Survival with covariates",
            kind="survival",
            columns=columns,
            rows=rows,
        ),
        SurvivalParams(),
    )
    assert result.rows.subjects == 6
    assert [curve.group for curve in result.curves] == ["A", "B"]
    assert result.log_rank.available is True
    assert result.rows.missing_rows == 0


def test_fit_cox_raises_on_degenerate_real_data() -> None:
    import numpy as np

    time = np.array([1.0, 2.0, 3.0, 4.0, 5.0, 6.0])
    event = np.array([1, 0, 1, 0, 1, 0])

    # Collinear covariates: one column is an exact multiple of the other.
    collinear = np.array(
        [[1.0, 2.0], [3.0, 6.0], [4.0, 8.0], [5.0, 10.0], [2.0, 4.0], [6.0, 12.0]]
    )
    with pytest.raises(CoxFitError):
        fit_cox(collinear, time, event, "efron")

    # Non-finite design matrix.
    non_finite = np.array(
        [[1.0, 2.0], [3.0, float("nan")], [4.0, 8.0], [5.0, 10.0], [2.0, 4.0], [6.0, 12.0]]
    )
    with pytest.raises(CoxFitError):
        fit_cox(non_finite, time, event, "efron")
