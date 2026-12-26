from __future__ import annotations

import pytest

from app.stats.contingency import (
    ContingencyColumn,
    ContingencyInput,
    ContingencyInputError,
    ContingencyParams,
    compute_contingency,
)


def _input(
    rows: list[list[str | None]],
    *,
    kind: str = "contingency",
    columns: list[ContingencyColumn] | None = None,
) -> ContingencyInput:
    return ContingencyInput(
        table_id=5,
        table_name="Counts",
        kind=kind,
        columns=columns
        if columns is not None
        else [
            ContingencyColumn(title="Row", role="label"),
            ContingencyColumn(title="Disease", role="value"),
            ContingencyColumn(title="No disease", role="value"),
        ],
        rows=rows,
    )


def test_contingency_counts_totals_and_expected() -> None:
    result = compute_contingency(
        _input([["Exposed", "20", "10"], ["Unexposed", "8", "22"]]),
        ContingencyParams(),
    )
    assert result.row_labels == ["Exposed", "Unexposed"]
    assert result.column_labels == ["Disease", "No disease"]
    assert result.counts == [[20, 10], [8, 22]]
    assert result.row_totals == [30, 30]
    assert result.column_totals == [28, 32]
    assert result.grand_total == 60
    assert result.expected == [[14.0, 16.0], [14.0, 16.0]]
    assert result.chi_square.available is True
    assert result.chi_square.df == 1
    assert result.chi_square.statistic == pytest.approx(9.642857142857142)
    assert result.chi_square.p_value == pytest.approx(0.00190089325044667)
    assert result.odds_ratio.estimate == pytest.approx(5.5)
    assert result.relative_risk.estimate == pytest.approx(2.5)
    assert "Chi-square" in result.summary
    assert "odds ratio" in result.summary


def test_contingency_blank_cells_are_zero_and_bad_counts_fail() -> None:
    result = compute_contingency(
        _input([["Exposed", None, "10"], ["Unexposed", " 8 ", "22"]]),
        ContingencyParams(),
    )
    assert result.counts == [[0, 10], [8, 22]]

    for bad in ("-1", "1.5", "abc"):
        with pytest.raises(ContingencyInputError, match="non-negative whole number"):
            compute_contingency(
                _input([["Exposed", bad, "10"], ["Unexposed", "8", "22"]]),
                ContingencyParams(),
            )


def test_contingency_input_structure_errors() -> None:
    with pytest.raises(ContingencyInputError, match="Contingency tables"):
        compute_contingency(
            _input([["Exposed", "20", "10"], ["Unexposed", "8", "22"]], kind="column"),
            ContingencyParams(),
        )
    with pytest.raises(ContingencyInputError, match="first column"):
        compute_contingency(
            _input(
                [["20", "10", "x"]],
                columns=[
                    ContingencyColumn(title="A", role="value"),
                    ContingencyColumn(title="B", role="value"),
                    ContingencyColumn(title="Row", role="label"),
                ],
            ),
            ContingencyParams(),
        )
    with pytest.raises(ContingencyInputError, match="at least two count columns"):
        compute_contingency(
            _input(
                [["20"]],
                columns=[
                    ContingencyColumn(title="Row", role="label"),
                    ContingencyColumn(title="A", role="value"),
                ],
            ),
            ContingencyParams(),
        )


def test_contingency_blank_row_labels_get_fallbacks() -> None:
    result = compute_contingency(
        _input([[None, "20", "10"], ["   ", "8", "22"]]),
        ContingencyParams(),
    )
    assert result.row_labels == ["Row 1", "Row 2"]


def test_contingency_yates_correction_reduces_statistic() -> None:
    rows = [["Group 1", "4", "1"], ["Group 2", "1", "4"]]
    uncorrected = compute_contingency(_input(rows), ContingencyParams())
    corrected = compute_contingency(_input(rows), ContingencyParams(yates_correction=True))
    assert uncorrected.chi_square.yates_correction is False
    assert corrected.chi_square.yates_correction is True
    assert corrected.chi_square.statistic is not None
    assert uncorrected.chi_square.statistic is not None
    assert corrected.chi_square.statistic < uncorrected.chi_square.statistic
    assert corrected.chi_square.df == 1


def test_contingency_non_2x2_yates_request_stays_uncorrected_in_result() -> None:
    rows = [["Low", "10", "20"], ["Mid", "15", "25"], ["High", "8", "12"]]
    uncorrected = compute_contingency(_input(rows), ContingencyParams())
    requested = compute_contingency(_input(rows), ContingencyParams(yates_correction=True))
    assert requested.params.yates_correction is True
    assert requested.chi_square.yates_correction is True
    assert requested.chi_square.statistic == pytest.approx(uncorrected.chi_square.statistic)
    assert "Yates" not in requested.summary
    assert "uncorrected" in requested.summary

    two_by_two = compute_contingency(
        _input([["Group 1", "4", "1"], ["Group 2", "1", "4"]]),
        ContingencyParams(yates_correction=True),
    )
    assert "with Yates correction" in two_by_two.summary


def test_contingency_zero_cell_keeps_fisher_but_drops_effect_sizes() -> None:
    result = compute_contingency(
        _input([["Group 1", "5", "0"], ["Group 2", "2", "4"]]),
        ContingencyParams(),
    )
    assert result.chi_square.available is True
    assert result.fisher_exact.available is True
    assert result.fisher_exact.p_value == pytest.approx(0.06060606060606061)
    assert result.odds_ratio.available is False
    assert result.odds_ratio.estimate is None
    assert result.odds_ratio.note
    assert result.relative_risk.available is False
    assert result.relative_risk.note


def test_contingency_non_2x2_tables_only_use_chi_square() -> None:
    result = compute_contingency(
        _input(
            [["Low", "10", "20"], ["Mid", "15", "25"], ["High", "8", "12"]],
        ),
        ContingencyParams(),
    )
    assert result.chi_square.available is True
    assert result.chi_square.df == 2
    assert result.fisher_exact.available is False
    assert "2 by 2" in (result.fisher_exact.note or "")
    assert result.odds_ratio.available is False
    assert result.relative_risk.available is False
    assert "2 by 2" in (result.odds_ratio.note or "")


def test_contingency_zero_total_and_single_row_are_unavailable() -> None:
    empty_row = compute_contingency(
        _input([["Group 1", "0", "0"], ["Group 2", "4", "6"]]),
        ContingencyParams(),
    )
    assert empty_row.expected is None
    assert empty_row.chi_square.available is False
    assert empty_row.fisher_exact.available is False
    assert empty_row.odds_ratio.available is False
    assert empty_row.relative_risk.available is False
    assert empty_row.chi_square.note
    assert "Every row and column" in empty_row.summary or "not available" in empty_row.summary

    single_row = compute_contingency(
        _input([["Only", "4", "6"]]),
        ContingencyParams(),
    )
    assert single_row.chi_square.available is False
    assert single_row.fisher_exact.available is False


def test_contingency_checks_and_param_validation() -> None:
    standard = compute_contingency(
        _input([["Exposed", "20", "10"], ["Unexposed", "8", "22"]]),
        ContingencyParams(),
    )
    expected_check = next(check for check in standard.checks if check.name == "Expected counts")
    assert expected_check.status == "passed"

    small = compute_contingency(
        _input([["Group 1", "4", "1"], ["Group 2", "1", "4"]]),
        ContingencyParams(),
    )
    small_check = next(check for check in small.checks if check.name == "Expected counts")
    assert small_check.status == "warning"
    assert "below 5" in small_check.detail

    for kwargs in (
        {"alpha": 0.0},
        {"alpha": 1.0},
        {"confidence_level": 0.0},
        {"confidence_level": 1.0},
    ):
        with pytest.raises(ValueError):
            ContingencyParams(**kwargs)
