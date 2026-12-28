from __future__ import annotations

from pathlib import Path

from tests.golden.golden_checks import load_rows, load_table


def test_load_table_reads_header_rows_and_blank_cells(tmp_path: Path) -> None:
    (tmp_path / "input.csv").write_text("X,Y,Z\n1,,3\n,2,\n4,5,6\n", encoding="utf-8")

    header, rows = load_table(tmp_path)

    assert header == ["X", "Y", "Z"]
    assert rows == [
        ["1", None, "3"],
        [None, "2", None],
        ["4", "5", "6"],
    ]


def test_load_table_reads_named_file_and_quoted_fields(tmp_path: Path) -> None:
    (tmp_path / "case.csv").write_text('label,value\n"a,b",1\n"",2\n', encoding="utf-8")

    header, rows = load_table(tmp_path, "case.csv")

    assert header == ["label", "value"]
    assert rows == [["a,b", "1"], [None, "2"]]


def test_load_table_handles_header_only_file(tmp_path: Path) -> None:
    (tmp_path / "input.csv").write_text("X,Y\n", encoding="utf-8")

    header, rows = load_table(tmp_path)

    assert header == ["X", "Y"]
    assert rows == []


def test_load_rows_matches_load_table_rows(tmp_path: Path) -> None:
    (tmp_path / "input.csv").write_text("X,Y\n1,\n,2\n", encoding="utf-8")

    assert load_rows(tmp_path) == load_table(tmp_path)[1]


def test_load_rows_reads_named_file(tmp_path: Path) -> None:
    (tmp_path / "other.csv").write_text("X\n\n3\n", encoding="utf-8")

    assert load_rows(tmp_path, "other.csv") == [[], ["3"]]
