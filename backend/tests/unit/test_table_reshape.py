from __future__ import annotations

from typing import Any

import pytest

from app.api.schemas import TableReshapeColumn, TableReshapeRequest
from app.services.table_reshape import TableReshapeError, build_table_reshape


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


def _mapping(*entries: tuple[int, str, str, str | None]) -> list[TableReshapeColumn]:
    return [
        TableReshapeColumn(source_column_index=index, title=title, role=role, group=group)
        for index, title, role, group in entries
    ]


def _request(
    *,
    target_kind: str = "column",
    mapping: list[TableReshapeColumn],
    name: str = "Reshaped",
) -> TableReshapeRequest:
    return TableReshapeRequest(name=name, target_kind=target_kind, columns=mapping)


def test_reshape_reorders_and_renames_columns_and_rows() -> None:
    columns = _columns(
        ("A", "label", None, None),
        ("B", "value", "Rep", None),
        ("C", "value", None, "[A] + [B]"),
    )
    rows: list[list[str | None]] = [
        ["x", "1", "x1"],
        ["y", "2", None],
    ]
    params = _request(
        target_kind="multiple_variables",
        mapping=_mapping(
            (2, "  Sum  ", "value", "  "),
            (0, "A", "value", "Batch"),
            (1, "B", "value", " Rep "),
        ),
    )

    new_columns, new_rows = build_table_reshape(columns, rows, params)

    assert new_columns == [
        {"title": "Sum", "role": "value", "group": None, "formula": "[A] + [B]"},
        {"title": "A", "role": "value", "group": "Batch"},
        {"title": "B", "role": "value", "group": "Rep"},
    ]
    assert new_rows == [
        ["x1", "x", "1"],
        [None, "y", "2"],
    ]


def test_reshape_mapping_can_assign_roles_and_target_kind() -> None:
    columns = _columns(
        ("Time", "value", None, None),
        ("Event", "value", None, None),
        ("Group", "value", None, None),
    )
    rows = [["1", "1", "A"]]
    params = _request(
        target_kind="survival",
        mapping=_mapping(
            (0, "Time", "time", None),
            (1, "Event", "event", None),
            (2, "Group", "group", None),
        ),
    )

    new_columns, new_rows = build_table_reshape(columns, rows, params)

    assert [column["role"] for column in new_columns] == ["time", "event", "group"]
    assert new_rows == rows


def test_reshape_requires_each_source_column_exactly_once() -> None:
    columns = _columns(
        ("A", "value", None, None),
        ("B", "value", None, None),
    )
    rows = [["1", "2"]]

    with pytest.raises(TableReshapeError, match="exactly once"):
        build_table_reshape(
            columns,
            rows,
            _request(mapping=_mapping((0, "A", "value", None))),
        )
    with pytest.raises(TableReshapeError, match="cannot repeat"):
        build_table_reshape(
            columns,
            rows,
            _request(
                mapping=_mapping(
                    (0, "A", "value", None),
                    (0, "A again", "value", None),
                )
            ),
        )
    with pytest.raises(TableReshapeError, match="outside the table"):
        build_table_reshape(
            columns,
            rows,
            _request(
                mapping=_mapping(
                    (0, "A", "value", None),
                    (1, "B", "value", None),
                    (4, "C", "value", None),
                )
            ),
        )


def test_reshape_rejects_blank_titles() -> None:
    columns = _columns(("A", "value", None, None))
    rows = [["1"]]

    with pytest.raises(TableReshapeError, match="title cannot be blank"):
        build_table_reshape(
            columns,
            rows,
            _request(mapping=_mapping((0, "   ", "value", None))),
        )


def test_reshape_keeps_formula_metadata_for_remapped_columns() -> None:
    columns = _columns(
        ("A", "value", None, None),
        ("B", "value", None, "[A] * 2"),
    )
    rows = [["3", "6"]]
    params = _request(
        target_kind="multiple_variables",
        mapping=_mapping(
            (1, "Double", "value", None),
            (0, "A", "value", None),
        ),
    )

    new_columns, new_rows = build_table_reshape(columns, rows, params)

    assert new_columns[0]["formula"] == "[A] * 2"
    assert new_rows == [["6", "3"]]


def test_reshape_rejects_formula_reference_changes() -> None:
    columns = _columns(
        ("A", "value", None, None),
        ("B", "value", None, None),
        ("Total", "value", None, "[A] + [B]"),
    )
    rows = [["1", "2", "3"]]

    with pytest.raises(TableReshapeError, match="same columns"):
        build_table_reshape(
            columns,
            rows,
            _request(
                target_kind="multiple_variables",
                mapping=_mapping(
                    (0, "Years", "value", None),
                    (1, "B", "value", None),
                    (2, "Total", "value", None),
                ),
            ),
        )
    with pytest.raises(TableReshapeError, match="same columns"):
        build_table_reshape(
            columns,
            rows,
            _request(
                target_kind="multiple_variables",
                mapping=_mapping(
                    (1, "A", "value", None),
                    (0, "B", "value", None),
                    (2, "Total", "value", None),
                ),
            ),
        )


def test_reshape_allows_renaming_the_calculated_column_itself() -> None:
    columns = _columns(
        ("A", "value", None, None),
        ("Total", "value", None, "[A] * 2"),
    )
    rows = [["3", "6"]]
    params = _request(
        target_kind="multiple_variables",
        mapping=_mapping(
            (0, "A", "value", None),
            (1, "Double", "value", None),
        ),
    )

    new_columns, new_rows = build_table_reshape(columns, rows, params)

    assert new_columns[1] == {
        "title": "Double",
        "role": "value",
        "group": None,
        "formula": "[A] * 2",
    }
    assert new_rows == [["3", "6"]]
