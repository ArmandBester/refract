from __future__ import annotations

import io
from typing import Literal

from openpyxl import load_workbook

from app.io.csv_import import CsvImportError

_MAX_ROWS = 10_000
_MAX_COLUMNS = 500
_MAX_CELL_LENGTH = 5_000


def parse_excel_bytes(
    data: bytes,
    *,
    has_header: bool = True,
    sheet: str | None = None,
) -> tuple[list[str], list[list[str | None]]]:
    """Parse an .xlsx workbook into trimmed titles and rectangular cell rows."""
    if not data:
        raise CsvImportError("Excel file is empty")
    try:
        workbook = load_workbook(io.BytesIO(data), data_only=True, read_only=True)
    except Exception as exc:  # noqa: BLE001
        raise CsvImportError(f"Could not read Excel file: {exc}") from exc
    try:
        worksheet = workbook[sheet] if sheet and sheet in workbook.sheetnames else workbook.active
        raw_rows: list[list[str]] = []
        for row in worksheet.iter_rows(values_only=True):
            cells = ["" if value is None else str(value).strip() for value in row]
            if any(cells):
                raw_rows.append(cells)
    finally:
        workbook.close()

    if not raw_rows:
        raise CsvImportError("Excel sheet contains no data")

    if has_header:
        titles = list(raw_rows[0])
        data_rows = raw_rows[1:]
    else:
        titles = []
        data_rows = raw_rows

    width = max([len(titles), *(len(row) for row in data_rows)] if data_rows else [len(titles)])
    if width == 0:
        raise CsvImportError("Excel sheet contains no columns")
    if width > _MAX_COLUMNS:
        raise CsvImportError(f"Excel sheet has {width} columns; the limit is {_MAX_COLUMNS}")
    if len(data_rows) > _MAX_ROWS:
        raise CsvImportError(
            f"Excel sheet has {len(data_rows)} data rows; the limit is {_MAX_ROWS}"
        )

    normalized_titles: list[str] = []
    for index in range(width):
        title = titles[index] if index < len(titles) else ""
        if len(title) > 200:
            raise CsvImportError(f"Column header {index + 1} is longer than 200 characters")
        normalized_titles.append(title or f"Column {index + 1}")

    normalized_rows: list[list[str | None]] = []
    for row_index, raw_row in enumerate(data_rows, start=1):
        padded = raw_row + [""] * (width - len(raw_row))
        normalized_cells: list[str | None] = []
        for value in padded:
            if len(value) > _MAX_CELL_LENGTH:
                raise CsvImportError(
                    f"Cell ({row_index}, column {len(normalized_cells) + 1}) is longer than "
                    f"{_MAX_CELL_LENGTH} characters"
                )
            normalized_cells.append(value if value else None)
        normalized_rows.append(normalized_cells)

    return normalized_titles, normalized_rows


