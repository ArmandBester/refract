from __future__ import annotations

import pytest

from app.io.csv_import import CsvImportError, parse_delimited_text


def test_parse_csv_with_header_and_blanks() -> None:
    titles, rows = parse_delimited_text(
        "Name,Value,Note\nA,1.5,\nB,2.5,x\n\n",
        has_header=True,
    )
    assert titles == ["Name", "Value", "Note"]
    assert rows == [["A", "1.5", None], ["B", "2.5", "x"]]


def test_parse_without_header_and_pads_short_rows() -> None:
    titles, rows = parse_delimited_text("1,2,3\n4,5\n", has_header=False)
    assert titles == ["Column 1", "Column 2", "Column 3"]
    assert rows == [["1", "2", "3"], ["4", "5", None]]


def test_blank_headers_get_default_titles() -> None:
    titles, rows = parse_delimited_text(",B\n1,2\n", has_header=True)
    assert titles == ["Column 1", "B"]
    assert rows == [["1", "2"]]


def test_auto_detects_tabs_and_semicolons() -> None:
    titles, rows = parse_delimited_text("a\tb\n1\t2\n", has_header=True)
    assert titles == ["a", "b"]
    assert rows == [["1", "2"]]

    titles, rows = parse_delimited_text("a;b\n1;2\n", has_header=True)
    assert titles == ["a", "b"]
    assert rows == [["1", "2"]]


def test_explicit_delimiter_and_quoted_fields() -> None:
    titles, rows = parse_delimited_text('a;b\n"hello; world";2\n', has_header=True, delimiter=";")
    assert titles == ["a", "b"]
    assert rows == [["hello; world", "2"]]


def test_bom_and_whitespace_are_trimmed() -> None:
    titles, rows = parse_delimited_text("\ufeff a , b \n 1 , 2 \n", has_header=True)
    assert titles == ["a", "b"]
    assert rows == [["1", "2"]]


def test_rejects_empty_input() -> None:
    with pytest.raises(CsvImportError, match="empty"):
        parse_delimited_text("  \n\t\n", has_header=True)


def test_rejects_too_many_columns() -> None:
    text = ",".join(str(i) for i in range(501))
    with pytest.raises(CsvImportError, match="501 columns"):
        parse_delimited_text(text, has_header=True)


def test_rejects_overlong_cell() -> None:
    with pytest.raises(CsvImportError, match="longer than 5000"):
        parse_delimited_text("a\n" + "x" * 5001 + "\n", has_header=True)
