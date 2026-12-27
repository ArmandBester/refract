from __future__ import annotations

import json

import pytest

from app.stats.parts_of_whole import (
    PartsOfWholeColumn,
    PartsOfWholeInput,
    PartsOfWholeInputError,
    PartsOfWholeParams,
    compute_parts_of_whole,
)


def _input(
    rows: list[list[str | None]],
    *,
    kind: str = "parts_of_whole",
    columns: list[PartsOfWholeColumn] | None = None,
) -> PartsOfWholeInput:
    return PartsOfWholeInput(
        table_id=5,
        table_name="Shares",
        kind=kind,
        columns=columns
        if columns is not None
        else [
            PartsOfWholeColumn(title="Label", role="label"),
            PartsOfWholeColumn(title="Value", role="value"),
        ],
        rows=rows,
    )


def test_parts_of_whole_values_and_percentages() -> None:
    result = compute_parts_of_whole(
        _input([["A", "1"], ["B", "2"], ["C", "1"]]), PartsOfWholeParams()
    )
    assert result.available is True
    assert result.total == 4.0
    assert [slice_.label for slice_ in result.slices] == ["A", "B", "C"]
    assert [slice_.value for slice_ in result.slices] == [1.0, 2.0, 1.0]
    assert [slice_.proportion for slice_ in result.slices] == pytest.approx([0.25, 0.5, 0.25])
    assert [slice_.percent for slice_ in result.slices] == pytest.approx([25.0, 50.0, 25.0])
    assert result.rows.total_rows == 3
    assert result.rows.used_rows == 3
    assert result.rows.ignored_rows == 0
    assert result.params == PartsOfWholeParams()
    assert "total" in result.summary
    assert "25%" in result.summary
    assert result.checks
    json.dumps(result.model_dump(), allow_nan=False)


def test_parts_of_whole_blank_rows_labels_and_values() -> None:
    result = compute_parts_of_whole(
        _input(
            [
                ["", "3"],
                [None, ""],
                [None, "7"],
                ["Zero", None],
            ]
        ),
        PartsOfWholeParams(),
    )
    assert result.rows.total_rows == 4
    assert result.rows.used_rows == 3
    assert result.rows.ignored_rows == 1
    assert [slice_.label for slice_ in result.slices] == ["Row 1", "Row 3", "Zero"]
    assert [slice_.value for slice_ in result.slices] == [3.0, 7.0, 0.0]
    assert any("ignored" in note for note in result.notes)
    assert any(
        check.name == "Complete rows" and check.status == "warning" for check in result.checks
    )


def test_parts_of_whole_zero_total_is_unavailable() -> None:
    result = compute_parts_of_whole(_input([["A", "0"], ["B", ""]]), PartsOfWholeParams())
    assert result.available is False
    assert result.total == 0.0
    assert [slice_.proportion for slice_ in result.slices] == [None, None]
    assert [slice_.percent for slice_ in result.slices] == [None, None]
    assert "not available" in result.summary
    assert any(
        check.name == "Positive total" and check.status == "warning" for check in result.checks
    )


def test_parts_of_whole_empty_table_is_unavailable() -> None:
    result = compute_parts_of_whole(_input([]), PartsOfWholeParams())
    assert result.available is False
    assert result.slices == []
    assert "not available" in result.summary


def test_parts_of_whole_validation_errors() -> None:
    with pytest.raises(PartsOfWholeInputError, match="Parts-of-whole tables"):
        compute_parts_of_whole(_input([["A", "1"]], kind="column"), PartsOfWholeParams())
    with pytest.raises(PartsOfWholeInputError, match="label column first"):
        compute_parts_of_whole(
            _input(
                [["A", "1"]],
                columns=[PartsOfWholeColumn(title="Value", role="value")],
            ),
            PartsOfWholeParams(),
        )
    for value in ("-1", "abc", "nan", "inf"):
        with pytest.raises(PartsOfWholeInputError, match="non-negative number"):
            compute_parts_of_whole(_input([["A", value]]), PartsOfWholeParams())
