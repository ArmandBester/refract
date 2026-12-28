from __future__ import annotations

import csv
import json
import math
from collections.abc import Sequence
from pathlib import Path
from typing import Any, cast


def load_table(
    golden_dir: Path, name: str = "input.csv"
) -> tuple[list[str], list[list[str | None]]]:
    path = golden_dir / name
    with path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.reader(handle))
    if not rows or not rows[0]:
        raise ValueError(f"{path}: CSV file is empty")
    expected_width = len(rows[0])
    normalized_rows: list[list[str | None]] = []
    for row_number, row in enumerate(rows[1:], start=2):
        if len(row) != expected_width:
            raise ValueError(
                f"{path}: row {row_number} has the wrong number of columns: "
                f"{len(row)} instead of {expected_width}"
            )
        normalized_rows.append([cell if cell != "" else None for cell in row])
    return rows[0], normalized_rows


def load_rows(golden_dir: Path, name: str = "input.csv") -> list[list[str | None]]:
    return load_table(golden_dir, name)[1]


def load_json(golden_dir: Path, name: str = "expected.json") -> dict[str, Any]:
    path = golden_dir / name
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path}: JSON root must be an object, got {type(data).__name__}")
    return cast(dict[str, Any], data)


def load_expected(golden_dir: Path) -> dict[str, Any]:
    return load_json(golden_dir)


def assert_close(
    actual: float | None,
    expected: float | None,
    *,
    label: str,
    rtol: float = 1e-4,
    atol: float = 1e-6,
) -> None:
    if expected is None:
        assert actual is None, f"{label}: expected None, got {actual!r}"
        return
    assert actual is not None, f"{label}: expected {expected!r}, got None"
    assert math.isclose(actual, expected, rel_tol=rtol, abs_tol=atol), (
        f"{label}: expected {expected!r}, got {actual!r}"
    )


def assert_close_sequence(
    actual: Sequence[float | None],
    expected: Sequence[float | None],
    *,
    label: str,
    rtol: float = 1e-4,
    atol: float = 1e-6,
) -> None:
    assert len(actual) == len(expected), (
        f"{label}: expected {len(expected)} values, got {len(actual)}"
    )
    for index, (actual_value, expected_value) in enumerate(zip(actual, expected, strict=True)):
        assert_close(
            actual_value,
            expected_value,
            label=f"{label}[{index}]",
            rtol=rtol,
            atol=atol,
        )


def assert_normality(
    actual: Any,
    expected: Any,
    *,
    label: str,
    rtol: float = 1e-7,
    atol: float = 1e-9,
    check_p_range: bool = True,
    require_absent: bool = True,
    note_message: str | None = None,
) -> None:
    assert actual.available is expected["available"], f"{label}: availability"
    if expected["available"]:
        assert_close(
            actual.statistic,
            expected["statistic"],
            label=f"{label}.statistic",
            rtol=rtol,
            atol=atol,
        )
        assert_close(
            actual.p_value,
            expected["p_value"],
            label=f"{label}.p_value",
            rtol=rtol,
            atol=atol,
        )
        if check_p_range:
            assert actual.p_value is not None
            assert 0.0 <= actual.p_value <= 1.0
    else:
        if require_absent:
            assert actual.statistic is None
            assert actual.p_value is None
        if note_message is None:
            assert actual.note
        else:
            assert actual.note, note_message
