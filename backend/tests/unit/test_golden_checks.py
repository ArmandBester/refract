from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from tests.golden.golden_checks import load_expected, load_json, load_rows, load_table


def _error_message(action: Callable[[], object]) -> str:
    with pytest.raises(ValueError) as error:
        action()
    return str(error.value)


def test_load_table_normalizes_blank_cells(tmp_path: Path) -> None:
    (tmp_path / "input.csv").write_text("X,Y,Z\n1,,3\n,2,\n4,5,6\n", encoding="utf-8")

    header, rows = load_table(tmp_path)

    assert header == ["X", "Y", "Z"]
    assert rows == [
        ["1", None, "3"],
        [None, "2", None],
        ["4", "5", "6"],
    ]


def test_load_table_reads_named_file_with_quoted_fields(tmp_path: Path) -> None:
    (tmp_path / "case.csv").write_text('label,value\n"a,b",1\n"",2\n', encoding="utf-8")

    header, rows = load_table(tmp_path, "case.csv")

    assert header == ["label", "value"]
    assert rows == [["a,b", "1"], [None, "2"]]


def test_load_rows_delegates_to_load_table(tmp_path: Path) -> None:
    (tmp_path / "input.csv").write_text("X,Y\n1,\n,2\n", encoding="utf-8")

    assert load_rows(tmp_path) == load_table(tmp_path)[1]


def test_load_expected_reads_json_object(tmp_path: Path) -> None:
    (tmp_path / "expected.json").write_text(
        '{"cases": [{"name": "a"}], "count": 2}', encoding="utf-8"
    )

    assert load_expected(tmp_path) == {"cases": [{"name": "a"}], "count": 2}


def test_load_json_reads_named_fixture(tmp_path: Path) -> None:
    (tmp_path / "parallel_normals.json").write_text(
        '{"replicates": 2, "values": [1, 2, 3]}', encoding="utf-8"
    )

    assert load_json(tmp_path, "parallel_normals.json") == {
        "replicates": 2,
        "values": [1, 2, 3],
    }


def test_load_table_rejects_empty_csv(tmp_path: Path) -> None:
    path = tmp_path / "input.csv"
    path.write_text("", encoding="utf-8")

    assert _error_message(lambda: load_table(tmp_path)) == f"{path}: CSV file is empty"


def test_load_table_rejects_uneven_csv(tmp_path: Path) -> None:
    path = tmp_path / "input.csv"
    path.write_text("X,Y\n1\n", encoding="utf-8")

    assert _error_message(lambda: load_table(tmp_path)) == (
        f"{path}: row 2 has the wrong number of columns: 1 instead of 2"
    )


def test_load_json_rejects_non_object_root(tmp_path: Path) -> None:
    path = tmp_path / "values.json"
    path.write_text("[1, 2, 3]", encoding="utf-8")

    assert _error_message(lambda: load_json(tmp_path, "values.json")) == (
        f"{path}: JSON root must be an object, got list"
    )
