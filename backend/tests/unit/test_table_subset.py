from __future__ import annotations

from typing import Any

import pytest

from app.api.schemas import (
    TableRowSelection,
    TableSubsetCondition,
    TableSubsetRequest,
)
from app.services.table_subset import TableSubsetError, build_table_subset


def _columns(*specs: tuple[str, str | None]) -> list[dict[str, Any]]:
    return [
        {
            "title": title,
            "role": "value",
            "group": None,
            **({"formula": formula} if formula is not None else {}),
        }
        for title, formula in specs
    ]


def _params(
    *,
    columns: list[int] | None = None,
    selection: TableRowSelection | None = None,
    conditions: list[TableSubsetCondition] | None = None,
    name: str = "Subset",
) -> TableSubsetRequest:
    return TableSubsetRequest(
        name=name,
        column_indices=columns if columns is not None else [0, 1, 2],
        row_selection=selection or TableRowSelection(mode="all"),
        conditions=conditions or [],
    )


@pytest.fixture
def base_columns() -> list[dict[str, Any]]:
    return _columns(("A", None), ("B", None), ("C", None))


@pytest.fixture
def base_rows() -> list[list[str | None]]:
    return [
        ["1", "10", "alpha"],
        ["2", "20", "Beta"],
        ["3", "30", "alpha"],
        ["4", "40", "gamma"],
    ]


def test_select_columns_in_requested_order(base_columns, base_rows) -> None:
    result_columns, result_rows = build_table_subset(
        base_columns, base_rows, _params(columns=[2, 0])
    )
    assert [column["title"] for column in result_columns] == ["C", "A"]
    assert result_columns[0]["role"] == "value"
    assert result_columns[0]["group"] is None
    assert result_rows == [["alpha", "1"], ["Beta", "2"], ["alpha", "3"], ["gamma", "4"]]


def test_row_selection_all_range_and_indices(base_columns, base_rows) -> None:
    _, all_rows = build_table_subset(base_columns, base_rows, _params())
    assert all_rows == base_rows

    _, range_rows = build_table_subset(
        base_columns,
        base_rows,
        _params(selection=TableRowSelection(mode="range", row_start=1, row_end=3)),
    )
    assert range_rows == base_rows[1:3]

    _, ordered_rows = build_table_subset(
        base_columns,
        base_rows,
        _params(
            columns=[0],
            selection=TableRowSelection(mode="indices", row_indices=[3, 1]),
        ),
    )
    assert ordered_rows == [["4"], ["2"]]

    _, empty_range = build_table_subset(
        base_columns,
        base_rows,
        _params(
            columns=[0],
            selection=TableRowSelection(mode="range", row_start=2, row_end=2),
        ),
    )
    assert empty_range == []


def test_rejects_invalid_column_and_row_selection(base_columns, base_rows) -> None:
    with pytest.raises(TableSubsetError, match="cannot repeat"):
        build_table_subset(base_columns, base_rows, _params(columns=[0, 0]))
    with pytest.raises(TableSubsetError, match="outside the table"):
        build_table_subset(base_columns, base_rows, _params(columns=[5]))
    with pytest.raises(TableSubsetError, match="outside the table"):
        build_table_subset(base_columns, base_rows, _params(columns=[-1]))

    with pytest.raises(TableSubsetError, match="not allowed for all rows"):
        build_table_subset(
            base_columns,
            base_rows,
            _params(selection=TableRowSelection(mode="all", row_start=0)),
        )
    with pytest.raises(TableSubsetError, match="needs row_start and row_end"):
        build_table_subset(
            base_columns,
            base_rows,
            _params(selection=TableRowSelection(mode="range", row_start=1)),
        )
    with pytest.raises(TableSubsetError, match="Row indices are not allowed"):
        build_table_subset(
            base_columns,
            base_rows,
            _params(
                selection=TableRowSelection(mode="range", row_start=0, row_end=2, row_indices=[0])
            ),
        )
    with pytest.raises(TableSubsetError, match="must not exceed"):
        build_table_subset(
            base_columns,
            base_rows,
            _params(selection=TableRowSelection(mode="range", row_start=3, row_end=2)),
        )
    with pytest.raises(TableSubsetError, match="outside the table"):
        build_table_subset(
            base_columns,
            base_rows,
            _params(selection=TableRowSelection(mode="range", row_start=0, row_end=5)),
        )
    with pytest.raises(TableSubsetError, match="Row indices are required"):
        build_table_subset(
            base_columns,
            base_rows,
            _params(selection=TableRowSelection(mode="indices")),
        )
    with pytest.raises(TableSubsetError, match="cannot repeat"):
        build_table_subset(
            base_columns,
            base_rows,
            _params(selection=TableRowSelection(mode="indices", row_indices=[0, 0])),
        )
    with pytest.raises(TableSubsetError, match="outside the table"):
        build_table_subset(
            base_columns,
            base_rows,
            _params(selection=TableRowSelection(mode="indices", row_indices=[-1])),
        )
    with pytest.raises(TableSubsetError, match="Row range is not allowed"):
        build_table_subset(
            base_columns,
            base_rows,
            _params(selection=TableRowSelection(mode="indices", row_start=0, row_indices=[0])),
        )


def test_condition_operators_and_missing_cells(base_columns, base_rows) -> None:
    columns = _columns(("A", None), ("B", None), ("Text", None))
    rows: list[list[str | None]] = [
        ["1", "5", "alpha"],
        ["1.0", "5", "Beta"],
        ["2", "5", "alpha"],
        ["x", "5", "alpha"],
        [None, "5", "alpha"],
        ["", "5", "alpha"],
        ["10", "5", "alpha"],
    ]

    def run(operator: str, value: str, column_index: int = 0) -> list[list[str | None]]:
        _, selected = build_table_subset(
            columns,
            rows,
            _params(
                columns=[0],
                conditions=[
                    TableSubsetCondition(column_index=column_index, operator=operator, value=value)
                ],
            ),
        )
        return selected

    assert run("equals", "1") == [["1"], ["1.0"]]
    assert run("equals", "alpha", 2) == [["1"], ["2"], ["x"], [None], [""], ["10"]]
    assert run("not_equals", "alpha", 2) == [["1.0"]]
    assert run("less_than", "10") == [["1"], ["1.0"], ["2"]]
    assert run("less_than_or_equal", "2") == [["1"], ["1.0"], ["2"]]
    assert run("greater_than", "2") == [["10"]]
    assert run("greater_than_or_equal", "2") == [["2"], ["10"]]
    assert run("contains", "ph", 2) == [["1"], ["2"], ["x"], [None], [""], ["10"]]
    assert run("contains", "ALPHA", 2) == []


def test_conditions_use_and_can_use_unselected_columns(base_columns, base_rows) -> None:
    _, selected = build_table_subset(
        base_columns,
        base_rows,
        _params(
            columns=[0],
            conditions=[
                TableSubsetCondition(column_index=1, operator="greater_than", value="15"),
                TableSubsetCondition(column_index=2, operator="contains", value="a"),
            ],
        ),
    )
    assert selected == [["2"], ["3"], ["4"]]
    _, none = build_table_subset(
        base_columns,
        base_rows,
        _params(
            columns=[0],
            conditions=[TableSubsetCondition(column_index=0, operator="greater_than", value="99")],
        ),
    )
    assert none == []


def test_conditions_apply_after_row_range(base_columns, base_rows) -> None:
    _, selected = build_table_subset(
        base_columns,
        base_rows,
        _params(
            columns=[0],
            selection=TableRowSelection(mode="range", row_start=1, row_end=4),
            conditions=[TableSubsetCondition(column_index=0, operator="greater_than", value="2")],
        ),
    )
    assert selected == [["3"], ["4"]]


def test_rejects_invalid_conditions(base_columns, base_rows) -> None:
    with pytest.raises(TableSubsetError, match="outside the table"):
        build_table_subset(
            base_columns,
            base_rows,
            _params(
                conditions=[TableSubsetCondition(column_index=5, operator="equals", value="1")]
            ),
        )
    with pytest.raises(TableSubsetError, match="cannot be blank"):
        build_table_subset(
            base_columns,
            base_rows,
            _params(
                conditions=[TableSubsetCondition(column_index=0, operator="equals", value="  ")]
            ),
        )
    with pytest.raises(TableSubsetError, match="finite number"):
        build_table_subset(
            base_columns,
            base_rows,
            _params(
                conditions=[
                    TableSubsetCondition(column_index=0, operator="less_than", value="high")
                ]
            ),
        )


def test_calculated_column_requires_selected_references() -> None:
    columns = _columns(
        ("A", None),
        ("B", None),
        ("Sum", "[A] + [B]"),
        ("Double", "[Sum] * 2"),
    )
    rows = [["1", "2", "3", "6"]]

    selected_columns, _ = build_table_subset(columns, rows, _params(columns=[0, 1, 2, 3]))
    assert selected_columns[2]["formula"] == "[A] + [B]"

    with pytest.raises(TableSubsetError, match="refers to column 'B'"):
        build_table_subset(columns, rows, _params(columns=[0, 2]))

    with pytest.raises(TableSubsetError, match="refers to column 'Sum'"):
        build_table_subset(columns, rows, _params(columns=[0, 1, 3]))

    _, only_double = build_table_subset(columns, rows, _params(columns=[0, 1, 2, 3]))
    assert only_double == rows
