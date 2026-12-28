from __future__ import annotations


def csv_shape_error(rows: list[list[str]], path: str) -> str | None:
    if not rows or not rows[0]:
        return f"{path}: CSV file is empty"
    expected_width = len(rows[0])
    for row_number, row in enumerate(rows[1:], start=2):
        if len(row) != expected_width:
            return (
                f"{path}: row {row_number} has the wrong number of columns: "
                f"{len(row)} instead of {expected_width}"
            )
    return None


def json_shape_error(data: object, path: str) -> str | None:
    if isinstance(data, dict):
        return None
    return f"{path}: JSON root must be an object, got {type(data).__name__}"
