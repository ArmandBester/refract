from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

from app.stats.parts_of_whole import (
    PartsOfWholeColumn,
    PartsOfWholeInput,
    PartsOfWholeParams,
    compute_parts_of_whole,
)

GOLDEN_DIR = Path(__file__).parent / "parts_of_whole"


def _assert_close(actual: float | None, expected: float | None, *, label: str) -> None:
    if expected is None:
        assert actual is None, f"{label}: expected None, got {actual!r}"
        return
    assert actual is not None, f"{label}: expected {expected!r}, got None"
    assert actual == pytest.approx(expected, rel=1e-9, abs=1e-12), (
        f"{label}: expected {expected!r}, got {actual!r}"
    )


def _input(file_name: str) -> PartsOfWholeInput:
    with (GOLDEN_DIR / file_name).open(newline="", encoding="utf-8") as handle:
        rows = list(csv.reader(handle))
    header = rows[0]
    body: list[list[str | None]] = [
        [cell if cell != "" else None for cell in row] for row in rows[1:]
    ]
    columns = [
        PartsOfWholeColumn(title=header[0], role="label"),
        PartsOfWholeColumn(title=header[1], role="value"),
    ]
    return PartsOfWholeInput(
        table_id=91,
        table_name="Parts golden data",
        kind="parts_of_whole",
        columns=columns,
        rows=body,
    )


def test_parts_of_whole_golden_against_r() -> None:
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    assert len(expected["cases"]) >= 6

    for case in expected["cases"]:
        params = PartsOfWholeParams()
        result = compute_parts_of_whole(_input(case["input_file"]), params)
        label = case["name"]

        assert result.table_id == 91
        assert result.table_name == "Parts golden data"
        assert result.kind == "parts_of_whole"
        assert result.params == params
        assert result.available is case["available"], f"{label}: available"
        assert result.total == pytest.approx(case["total"]), f"{label}: total"
        assert result.rows.total_rows == case["total_rows"], f"{label}: total rows"
        assert result.rows.used_rows == case["used_rows"], f"{label}: used rows"
        assert result.rows.ignored_rows == case["ignored_rows"], f"{label}: ignored rows"
        assert len(result.slices) == len(case["slices"]), f"{label}: slice count"
        for slice_, want in zip(result.slices, case["slices"], strict=True):
            prefix = f"{label}.{want['label']}"
            assert slice_.label == want["label"], f"{prefix}: label"
            _assert_close(slice_.value, want["value"], label=f"{prefix}.value")
            _assert_close(slice_.proportion, want["proportion"], label=f"{prefix}.proportion")
            _assert_close(slice_.percent, want["percent"], label=f"{prefix}.percent")
        assert result.checks, f"{label}: checks missing"
        assert all(check.detail for check in result.checks)
        assert result.summary, f"{label}: summary missing"
        json.dumps(result.model_dump(), allow_nan=False)
