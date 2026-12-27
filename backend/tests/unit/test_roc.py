from __future__ import annotations

import pytest

from app.stats.roc import (
    RocColumn,
    RocInput,
    RocInputError,
    RocParams,
    compute_roc,
)


def _input(
    rows: list[list[str | None]],
    *,
    columns: list[RocColumn] | None = None,
    kind: str = "column",
) -> RocInput:
    return RocInput(
        table_id=5,
        table_name="Markers",
        kind=kind,
        columns=columns
        or [
            RocColumn(title="Negative", role="value"),
            RocColumn(title="Positive", role="value"),
        ],
        rows=rows,
    )


_BASIC_ROWS: list[list[str | None]] = [
    ["1", "2"],
    ["2", "3"],
    ["2", "4"],
    ["3", "5"],
    ["4", "6"],
]


def test_roc_defaults_curve_and_summary() -> None:
    result = compute_roc(_input(_BASIC_ROWS), RocParams())
    assert result.available is True
    assert result.params == RocParams()
    assert result.params.positive_group == 1
    assert result.params.negative_group == 0
    assert result.params.alpha == 0.05
    assert result.params.confidence_level == 0.95
    assert result.negative_group.title == "Negative"
    assert result.negative_group.column_indices == [0]
    assert result.negative_group.n == 5
    assert result.positive_group.title == "Positive"
    assert result.positive_group.n == 5
    assert result.auc == pytest.approx(0.8)
    assert result.standard_error is not None
    assert result.ci_lower == pytest.approx(0.5159742349)
    assert result.ci_upper == 1.0
    assert result.p_value is not None and result.p_value < 0.05
    assert result.z == pytest.approx(2.0701966780)
    assert result.points[0].threshold is None
    assert result.points[0].sensitivity == 1.0
    assert result.points[0].specificity == 0.0
    assert result.points[-1].threshold is None
    assert result.points[-1].sensitivity == 0.0
    assert result.points[-1].specificity == 1.0
    assert [point.threshold for point in result.points[1:-1]] == [1.5, 2.5, 3.5, 4.5, 5.5]
    assert "statistically significant" in result.summary
    assert "AUC = 0.8000" in result.summary
    assert "DeLong" in result.summary
    assert any(check.name == "DeLong standard error" for check in result.checks)
    assert result.notes == []


def test_roc_group_order_reverses_auc() -> None:
    result = compute_roc(_input(_BASIC_ROWS), RocParams(positive_group=0, negative_group=1))
    assert result.negative_group.title == "Positive"
    assert result.positive_group.title == "Negative"
    assert result.auc == pytest.approx(0.2)
    assert result.z is not None and result.z < 0
    assert result.p_value == pytest.approx(0.0384339302)
    assert result.ci_lower == 0.0
    assert result.ci_upper == pytest.approx(0.4840257651)
    assert "statistically significant" in result.summary


def test_roc_grouped_table_pools_replicate_columns() -> None:
    columns = [
        RocColumn(title="R1", role="value", group="Control"),
        RocColumn(title="R2", role="value", group="Control"),
        RocColumn(title="R1", role="value", group="Disease"),
        RocColumn(title="R2", role="value", group="Disease"),
    ]
    rows: list[list[str | None]] = [
        ["1", "2", "2", "3"],
        ["2", "2", "4", "5"],
        ["3", "4", "6", None],
    ]
    result = compute_roc(
        _input(rows, columns=columns, kind="grouped"),
        RocParams(positive_group=1, negative_group=0),
    )
    assert result.negative_group.title == "Control"
    assert result.negative_group.column_indices == [0, 1]
    assert result.negative_group.n == 6
    assert result.positive_group.title == "Disease"
    assert result.positive_group.column_indices == [2, 3]
    assert result.positive_group.n == 5
    assert result.auc == pytest.approx(0.8166666666666667)
    assert result.points[0].sensitivity == 1.0
    assert result.points[0].specificity == 0.0


def test_roc_perfect_separation_and_one_value_groups() -> None:
    separated = compute_roc(_input([["1", "4"], ["2", "5"], ["3", "6"]]), RocParams())
    assert separated.auc == 1.0
    assert separated.standard_error == 0.0
    assert separated.ci_lower == 1.0
    assert separated.ci_upper == 1.0
    assert separated.z is None
    assert separated.p_value is None
    assert any("standard error is zero" in note for note in separated.notes)
    assert "not available" in separated.summary

    single = compute_roc(_input([["1", "2"]]), RocParams())
    assert single.available is True
    assert single.auc == 1.0
    assert single.standard_error is None
    assert single.ci_lower is None
    assert single.p_value is None
    assert any("at least two values" in note for note in single.notes)


def test_roc_unavailable_when_group_has_no_values() -> None:
    result = compute_roc(_input([["1", None], ["2", "abc"]]), RocParams())
    assert result.available is False
    assert result.auc is None
    assert result.points == []
    assert result.negative_group.n == 2
    assert result.positive_group.n == 0
    assert result.positive_group.non_numeric == 1
    assert any("non-numeric" in note for note in result.notes)
    assert "not available" in result.summary
    numeric_check = next(check for check in result.checks if check.name == "Numeric data")
    assert numeric_check.status == "warning"
    assert "Positive (1)" in numeric_check.detail
    assert any(check.status == "not_applicable" for check in result.checks)


def test_roc_validation_errors() -> None:
    with pytest.raises(ValueError, match="different groups"):
        RocParams(positive_group=1, negative_group=1)
    for kwargs in (
        {"alpha": 0.0},
        {"alpha": 1.0},
        {"confidence_level": 0.0},
        {"confidence_level": 1.0},
        {"positive_group": -1},
    ):
        with pytest.raises(ValueError):
            RocParams(**kwargs)

    with pytest.raises(RocInputError, match="Column and Grouped"):
        compute_roc(_input(_BASIC_ROWS, kind="xy"), RocParams())
    with pytest.raises(RocInputError, match="At least two groups"):
        compute_roc(
            _input(_BASIC_ROWS, columns=[RocColumn(title="Only", role="value")]),
            RocParams(),
        )
    with pytest.raises(RocInputError, match="positive_group = 2 is out of range"):
        compute_roc(_input(_BASIC_ROWS), RocParams(positive_group=2, negative_group=0))
    with pytest.raises(RocInputError, match="negative_group = 3 is out of range"):
        compute_roc(_input(_BASIC_ROWS), RocParams(positive_group=1, negative_group=3))


def test_roc_grouped_validation_errors() -> None:
    columns = [
        RocColumn(title="R1", role="value", group="Control"),
        RocColumn(title="R1", role="value", group="Disease"),
    ]
    with pytest.raises(RocInputError, match="negative_group = 2 is out of range"):
        compute_roc(
            _input([["1", "2"]], columns=columns, kind="grouped"),
            RocParams(positive_group=1, negative_group=2),
        )
