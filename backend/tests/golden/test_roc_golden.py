from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

from app.stats.roc import RocColumn, RocInput, RocParams, compute_roc

GOLDEN_DIR = Path(__file__).parent / "roc"


def _assert_close(actual: float | None, expected: float | None, *, label: str) -> None:
    if expected is None:
        assert actual is None, f"{label}: expected None, got {actual!r}"
        return
    assert actual is not None, f"{label}: expected {expected!r}, got None"
    assert actual == pytest.approx(expected, rel=1e-9, abs=1e-12), (
        f"{label}: expected {expected!r}, got {actual!r}"
    )


def _input(file_name: str) -> RocInput:
    with (GOLDEN_DIR / file_name).open(newline="", encoding="utf-8") as handle:
        rows = list(csv.reader(handle))
    header = rows[0]
    body: list[list[str | None]] = [
        [cell if cell != "" else None for cell in row] for row in rows[1:]
    ]
    columns = [
        RocColumn(title=header[0], role="value"),
        RocColumn(title=header[1], role="value"),
    ]
    return RocInput(
        table_id=92,
        table_name="ROC golden data",
        kind="column",
        columns=columns,
        rows=body,
    )


def test_roc_golden_against_r() -> None:
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    assert len(expected["cases"]) >= 10

    for case in expected["cases"]:
        params = RocParams(**case["params"])
        result = compute_roc(_input(case["input_file"]), params)
        label = case["name"]

        assert result.table_id == 92
        assert result.table_name == "ROC golden data"
        assert result.kind == "column"
        assert result.params == params
        assert result.negative_group.title == "Negative"
        assert result.positive_group.title == "Positive"
        assert result.negative_group.n == case["negative"]["n"], f"{label}: negative n"
        assert result.negative_group.missing == case["negative"]["missing"]
        assert result.negative_group.non_numeric == case["negative"]["non_numeric"]
        assert result.positive_group.n == case["positive"]["n"], f"{label}: positive n"
        assert result.positive_group.missing == case["positive"]["missing"]
        assert result.positive_group.non_numeric == case["positive"]["non_numeric"]

        want = case["result"]
        assert result.available is want["available"], f"{label}: available"
        _assert_close(result.auc, want["auc"], label=f"{label}.auc")
        _assert_close(result.standard_error, want["standard_error"], label=f"{label}.se")
        _assert_close(result.ci_lower, want["ci_lower"], label=f"{label}.ci_lower")
        _assert_close(result.ci_upper, want["ci_upper"], label=f"{label}.ci_upper")
        _assert_close(result.z, want["z"], label=f"{label}.z")
        _assert_close(result.p_value, want["p_value"], label=f"{label}.p")
        assert len(result.points) == len(want["points"]), f"{label}: point count"
        for point, want_point in zip(result.points, want["points"], strict=True):
            _assert_close(point.threshold, want_point["threshold"], label=f"{label}.threshold")
            _assert_close(point.sensitivity, want_point["sensitivity"], label=f"{label}.sens")
            _assert_close(point.specificity, want_point["specificity"], label=f"{label}.spec")

        assert result.checks, f"{label}: checks missing"
        assert all(check.detail for check in result.checks)
        assert result.summary, f"{label}: summary missing"
        json.dumps(result.model_dump(), allow_nan=False)
