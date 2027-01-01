from __future__ import annotations

import io

import openpyxl

from app.io.excel_import import parse_excel_bytes
from app.io.csv_import import CsvImportError


def _make_workbook(rows: list[list[object]]) -> bytes:
    workbook = openpyxl.Workbook()
    sheet = workbook.active
    for row in rows:
        sheet.append(row)
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def test_parse_excel_bytes_with_header() -> None:
    data = _make_workbook([["A", "B"], [1, 2], [3, 4]])
    titles, rows = parse_excel_bytes(data, has_header=True)
    assert titles == ["A", "B"]
    assert rows == [["1", "2"], ["3", "4"]]


def test_parse_excel_bytes_without_header() -> None:
    data = _make_workbook([[1, 2], [3, 4]])
    titles, rows = parse_excel_bytes(data, has_header=False)
    assert titles == ["Column 1", "Column 2"]
    assert len(rows) == 2


def test_parse_excel_bytes_empty_raises() -> None:
    try:
        parse_excel_bytes(b"", has_header=True)
    except CsvImportError:
        return
    raise AssertionError("expected CsvImportError")
