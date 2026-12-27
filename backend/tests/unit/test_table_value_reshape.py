from __future__ import annotations

from typing import Any

import pytest

from app.api.schemas import (
    TableLongToWideRequest,
    TableWideToLongRequest,
    WideToLongValueColumn,
)
from app.services.table_value_reshape import (
    TableValueReshapeError,
    build_long_to_wide,
    build_wide_to_long,
)


def _columns(*specs: tuple[str, str, str | None, str | None]) -> list[dict[str, Any]]:
    return [
        {
            "title": title,
            "role": role,
            "group": group,
            **({"formula": formula} if formula is not None else {}),
        }
        for title, role, group, formula in specs
    ]


def _wide_request(
    *,
    key_column_indices: list[int],
    value_columns: list[tuple[int, str]],
    name_column_title: str = "Measure",
    value_column_title: str = "Value",
) -> TableWideToLongRequest:
    return TableWideToLongRequest(
        name="Long",
        key_column_indices=key_column_indices,
        value_columns=[
            WideToLongValueColumn(source_column_index=index, label=label)
            for index, label in value_columns
        ],
        name_column_title=name_column_title,
        value_column_title=value_column_title,
    )


def _long_request(
    *,
    key_column_indices: list[int],
    name_column_index: int = 1,
    value_column_index: int = 2,
) -> TableLongToWideRequest:
    return TableLongToWideRequest(
        name="Wide",
        key_column_indices=key_column_indices,
        name_column_index=name_column_index,
        value_column_index=value_column_index,
    )


def test_wide_to_long_stacks_value_columns_with_labels() -> None:
    columns = _columns(
        ("ID", "value", None, None),
        ("A", "value", None, None),
        ("B", "value", "Rep", None),
    )
    rows: list[list[str | None]] = [
        ["r1", "1", None],
        ["r2", "2", "4"],
    ]

    new_columns, new_rows = build_wide_to_long(
        columns,
        rows,
        _wide_request(
            key_column_indices=[0],
            value_columns=[(1, "A"), (2, "B")],
        ),
    )

    assert new_columns == [
        {"title": "ID", "role": "value", "group": None},
        {"title": "Measure", "role": "value", "group": None},
        {"title": "Value", "role": "value", "group": None},
    ]
    assert new_rows == [
        ["r1", "A", "1"],
        ["r1", "B", None],
        ["r2", "A", "2"],
        ["r2", "B", "4"],
    ]


def test_wide_to_long_can_drop_keys_and_uses_request_order() -> None:
    columns = _columns(
        ("A", "value", None, None),
        ("B", "value", None, None),
    )
    rows: list[list[str | None]] = [["1", "2"], ["3", "4"]]

    new_columns, new_rows = build_wide_to_long(
        columns,
        rows,
        _wide_request(
            key_column_indices=[],
            value_columns=[(1, "  Second  "), (0, "First")],
            name_column_title="  Series  ",
            value_column_title="  Reading  ",
        ),
    )

    assert [column["title"] for column in new_columns] == ["Series", "Reading"]
    assert new_rows == [
        ["Second", "2"],
        ["First", "1"],
        ["Second", "4"],
        ["First", "3"],
    ]


def test_wide_to_long_drops_formulas_and_copies_values() -> None:
    columns = _columns(
        ("A", "value", None, None),
        ("Double", "value", None, "[A] * 2"),
    )
    rows: list[list[str | None]] = [["3", "6"]]

    new_columns, new_rows = build_wide_to_long(
        columns,
        rows,
        _wide_request(
            key_column_indices=[],
            value_columns=[(0, "A"), (1, "Double")],
        ),
    )

    assert all("formula" not in column for column in new_columns)
    assert new_rows == [["A", "3"], ["Double", "6"]]


def test_wide_to_long_validates_indices_and_columns() -> None:
    columns = _columns(
        ("A", "value", None, None),
        ("B", "value", None, None),
        ("C", "value", None, None),
    )
    rows: list[list[str | None]] = [["1", "2", "3"]]

    with pytest.raises(TableValueReshapeError, match="outside the table"):
        build_wide_to_long(
            columns,
            rows,
            _wide_request(key_column_indices=[0], value_columns=[(1, "B"), (5, "X")]),
        )
    with pytest.raises(TableValueReshapeError, match="outside the table"):
        build_wide_to_long(
            columns,
            rows,
            _wide_request(key_column_indices=[0, 7], value_columns=[(1, "B"), (2, "C")]),
        )
    with pytest.raises(TableValueReshapeError, match="cannot repeat"):
        build_wide_to_long(
            columns,
            rows,
            _wide_request(key_column_indices=[0], value_columns=[(1, "B"), (1, "B2")]),
        )
    with pytest.raises(TableValueReshapeError, match="cannot repeat"):
        build_wide_to_long(
            columns,
            rows,
            _wide_request(key_column_indices=[0, 0], value_columns=[(1, "B"), (2, "C")]),
        )
    with pytest.raises(TableValueReshapeError, match="both a key column and a value column"):
        build_wide_to_long(
            columns,
            rows,
            _wide_request(key_column_indices=[0], value_columns=[(0, "A"), (1, "B")]),
        )
    with pytest.raises(TableValueReshapeError, match="must be listed as a key column or a value"):
        build_wide_to_long(
            columns,
            rows,
            _wide_request(key_column_indices=[0], value_columns=[(1, "B")]),
        )
    with pytest.raises(TableValueReshapeError, match="label cannot be blank"):
        build_wide_to_long(
            columns,
            rows,
            _wide_request(
                key_column_indices=[0],
                value_columns=[(1, "  "), (2, "C")],
            ),
        )
    with pytest.raises(TableValueReshapeError, match="labels cannot repeat"):
        build_wide_to_long(
            columns,
            rows,
            _wide_request(
                key_column_indices=[0],
                value_columns=[(1, "B"), (2, " B ")],
            ),
        )
    with pytest.raises(TableValueReshapeError, match="title cannot be blank"):
        build_wide_to_long(
            columns,
            rows,
            _wide_request(
                key_column_indices=[],
                value_columns=[(0, "A"), (1, "B"), (2, "C")],
                name_column_title="   ",
            ),
        )
    with pytest.raises(TableValueReshapeError, match="title cannot be blank"):
        build_wide_to_long(
            columns,
            rows,
            _wide_request(
                key_column_indices=[],
                value_columns=[(0, "A"), (1, "B"), (2, "C")],
                value_column_title="   ",
            ),
        )


def test_wide_to_long_rejects_more_than_row_limit() -> None:
    columns = _columns(("A", "value", None, None), ("B", "value", None, None))
    rows: list[list[str | None]] = [["1", "2"] for _ in range(5001)]

    with pytest.raises(TableValueReshapeError, match="more than 10000 rows"):
        build_wide_to_long(
            columns,
            rows,
            _wide_request(key_column_indices=[], value_columns=[(0, "A"), (1, "B")]),
        )


def test_long_to_wide_pivots_names_into_grouped_columns() -> None:
    columns = _columns(
        ("Subject", "value", None, None),
        ("Name", "value", None, None),
        ("Value", "value", None, None),
    )
    rows: list[list[str | None]] = [
        ["S1", "A", "1"],
        ["S1", "B", "2"],
        ["S2", "A", "3"],
        ["S2", "B", None],
    ]

    new_columns, new_rows = build_long_to_wide(
        columns,
        rows,
        _long_request(key_column_indices=[0]),
    )

    assert new_columns == [
        {"title": "Subject", "role": "value", "group": None},
        {"title": "A", "role": "value", "group": "A"},
        {"title": "B", "role": "value", "group": "B"},
    ]
    assert new_rows == [
        ["S1", "1", "2"],
        ["S2", "3", None],
    ]


def test_long_to_wide_matches_trimmed_text_and_missing_keys() -> None:
    columns = _columns(
        ("Subject", "value", None, None),
        ("Name", "value", None, None),
        ("Value", "value", None, None),
    )
    rows: list[list[str | None]] = [
        [" S1 ", " A ", "1"],
        ["S1", "B", "2"],
        [None, "B", "3"],
        ["", "A", "4"],
    ]

    new_columns, new_rows = build_long_to_wide(
        columns,
        rows,
        _long_request(key_column_indices=[0]),
    )

    assert [column["title"] for column in new_columns] == ["Subject", "A", "B"]
    assert new_rows == [
        [" S1 ", "1", "2"],
        [None, "4", "3"],
    ]


def test_long_to_wide_without_keys_makes_one_row() -> None:
    columns = _columns(
        ("Name", "value", None, None),
        ("Value", "value", None, None),
    )
    rows: list[list[str | None]] = [["A", "1"], ["B", "2"]]

    new_columns, new_rows = build_long_to_wide(
        columns,
        rows,
        _long_request(key_column_indices=[], name_column_index=0, value_column_index=1),
    )

    assert [column["title"] for column in new_columns] == ["A", "B"]
    assert new_rows == [["1", "2"]]


def test_long_to_wide_validates_indices() -> None:
    columns = _columns(
        ("Subject", "value", None, None),
        ("Name", "value", None, None),
        ("Value", "value", None, None),
    )
    rows: list[list[str | None]] = [["S1", "A", "1"]]

    with pytest.raises(TableValueReshapeError, match="outside the table"):
        build_long_to_wide(columns, rows, _long_request(key_column_indices=[0, 5]))
    with pytest.raises(TableValueReshapeError, match="outside the table"):
        build_long_to_wide(
            columns, rows, _long_request(key_column_indices=[0], name_column_index=9)
        )
    with pytest.raises(TableValueReshapeError, match="outside the table"):
        build_long_to_wide(
            columns, rows, _long_request(key_column_indices=[0], value_column_index=9)
        )
    with pytest.raises(TableValueReshapeError, match="cannot repeat"):
        build_long_to_wide(columns, rows, _long_request(key_column_indices=[0, 0]))
    with pytest.raises(TableValueReshapeError, match="both a key column and a value column"):
        build_long_to_wide(columns, rows, _long_request(key_column_indices=[1]))
    with pytest.raises(TableValueReshapeError, match="both a key column and a value column"):
        build_long_to_wide(columns, rows, _long_request(key_column_indices=[2]))
    with pytest.raises(TableValueReshapeError, match="Name and value columns must differ"):
        build_long_to_wide(
            columns,
            rows,
            _long_request(key_column_indices=[0], name_column_index=1, value_column_index=1),
        )
    with pytest.raises(TableValueReshapeError, match="must be a key column, the name column"):
        build_long_to_wide(columns, rows, _long_request(key_column_indices=[]))


def test_long_to_wide_rejects_blank_name_and_duplicate_pairs() -> None:
    columns = _columns(
        ("Subject", "value", None, None),
        ("Name", "value", None, None),
        ("Value", "value", None, None),
    )

    with pytest.raises(TableValueReshapeError, match="Row 2 name cell is blank"):
        build_long_to_wide(
            columns,
            [["S1", "A", "1"], ["S2", "   ", "2"]],
            _long_request(key_column_indices=[0]),
        )
    with pytest.raises(TableValueReshapeError, match="Rows 1 and 3 have the same key and name"):
        build_long_to_wide(
            columns,
            [["S1", "A", "1"], ["S2", "A", "2"], ["S1", " A ", "3"]],
            _long_request(key_column_indices=[0]),
        )


def test_long_to_wide_rejects_more_than_column_or_row_limit() -> None:
    columns = _columns(
        ("Subject", "value", None, None),
        ("Name", "value", None, None),
        ("Value", "value", None, None),
    )

    many_names = [["S1", f"N{index}", "1"] for index in range(500)]
    with pytest.raises(TableValueReshapeError, match="more than 500 columns"):
        build_long_to_wide(
            columns,
            many_names,
            _long_request(key_column_indices=[0]),
        )

    many_keys = [[f"S{index}", "A", "1"] for index in range(10_001)]
    with pytest.raises(TableValueReshapeError, match="more than 10000 rows"):
        build_long_to_wide(
            columns,
            many_keys,
            _long_request(key_column_indices=[0]),
        )
