from __future__ import annotations

import csv
import io
from typing import Literal

DelimiterChoice = Literal["auto", ",", "\t", ";"]

_MAX_ROWS = 10_000
_MAX_COLUMNS = 500
_MAX_CELL_LENGTH = 5_000
_DELIMITERS = ("\t", ";", ",")


class CsvImportError(ValueError):
    """Raised when uploaded delimited text cannot be converted into a table."""


def _detect_delimiter(text: str) -> str:
    for line in text.splitlines():
        if line.strip():
            counts = {delimiter: line.count(delimiter) for delimiter in _DELIMITERS}
            best = max(_DELIMITERS, key=lambda delimiter: counts[delimiter])
            return best if counts[best] > 0 else ","
    return ","


def parse_delimited_text(
    text: str,
    *,
    has_header: bool,
    delimiter: DelimiterChoice = "auto",
) -> tuple[list[str], list[list[str | None]]]:
    """Parse CSV/TSV text into trimmed column titles and rectangular cell rows.

    Empty cells become None, trailing all-empty rows are dropped, and short rows
    are padded with None. Column titles default to "Column N" when there is no
    header row or a header cell is blank.
    """
    cleaned = text.lstrip("\ufeff")
    if not cleaned.strip():
        raise CsvImportError("CSV is empty")

    chosen = _detect_delimiter(cleaned) if delimiter == "auto" else delimiter
    try:
        raw_rows = list(csv.reader(io.StringIO(cleaned, newline=""), delimiter=chosen))
    except csv.Error as exc:
        raise CsvImportError(f"Could not parse CSV: {exc}") from exc

    rows: list[list[str]] = []
    for raw_row in raw_rows:
        trimmed = [cell.strip() for cell in raw_row]
        if any(trimmed):
            rows.append(trimmed)

    if not rows:
        raise CsvImportError("CSV contains no data")

    if has_header:
        titles = list(rows[0])
        data_rows = rows[1:]
    else:
        titles = []
        data_rows = rows

    width = max([len(titles), *(len(row) for row in data_rows)] if data_rows else [len(titles)])
    if width == 0:
        raise CsvImportError("CSV contains no columns")
    if width > _MAX_COLUMNS:
        raise CsvImportError(f"CSV has {width} columns; the limit is {_MAX_COLUMNS}")
    if len(data_rows) > _MAX_ROWS:
        raise CsvImportError(f"CSV has {len(data_rows)} data rows; the limit is {_MAX_ROWS}")

    normalized_titles: list[str] = []
    for index in range(width):
        title = titles[index] if index < len(titles) else ""
        if len(title) > 200:
            raise CsvImportError(f"Column header {index + 1} is longer than 200 characters")
        normalized_titles.append(title or f"Column {index + 1}")

    normalized_rows: list[list[str | None]] = []
    for row_index, raw_row in enumerate(data_rows, start=1):
        padded = raw_row + [""] * (width - len(raw_row))
        cells: list[str | None] = []
        for value in padded:
            if len(value) > _MAX_CELL_LENGTH:
                raise CsvImportError(
                    f"Cell ({row_index}, column {len(cells) + 1}) is longer than "
                    f"{_MAX_CELL_LENGTH} characters"
                )
            cells.append(value if value else None)
        normalized_rows.append(cells)

    return normalized_titles, normalized_rows
