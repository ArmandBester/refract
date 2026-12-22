from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

import pytest

from app.stats.common import NormalityTest
from app.stats.two_group import (
    TwoGroupColumn,
    TwoGroupInput,
    TwoGroupParams,
    compute_two_group,
)

GOLDEN_DIR = Path(__file__).parent / "two_group"


def _load_input() -> tuple[list[str], list[list[str | None]]]:
    with (GOLDEN_DIR / "input.csv").open(newline="", encoding="utf-8") as handle:
        rows = list(csv.reader(handle))
    titles = rows[0]
    data: list[list[str | None]] = [
        [cell if cell != "" else None for cell in row] for row in rows[1:]
    ]
    return titles, data


def _assert_close(
    actual: float | None,
    expected: float | None,
    *,
    label: str,
    rel: float = 1e-7,
    abs_: float = 1e-9,
) -> None:
    if expected is None:
        assert actual is None, f"{label}: expected None, got {actual!r}"
        return
    assert actual is not None, f"{label}: expected {expected!r}, got None"
    assert actual == pytest.approx(expected, rel=rel, abs=abs_), (
        f"{label}: expected {expected!r}, got {actual!r}"
    )


def _check_normality(actual: NormalityTest, expected: dict[str, Any], *, label: str) -> None:
    assert actual.available is expected["available"], f"{label}: availability"
    if expected["available"]:
        _assert_close(actual.statistic, expected["statistic"], label=f"{label}.statistic")
        _assert_close(actual.p_value, expected["p_value"], label=f"{label}.p_value")
        assert actual.p_value is not None
        assert 0.0 <= actual.p_value <= 1.0
    else:
        assert actual.statistic is None
        assert actual.p_value is None
        assert actual.note


def _columns(titles: list[str], kind: str) -> list[TwoGroupColumn]:
    columns: list[TwoGroupColumn] = []
    for title in titles:
        group: str | None = None
        if kind == "grouped":
            if title in {"NormalA", "TiedA"}:
                group = "Pool A"
            elif title in {"NormalB", "TiedB"}:
                group = "Pool B"
        columns.append(TwoGroupColumn(title=title, role="value", group=group))
    return columns


def test_two_group_golden_against_r() -> None:
    """Compare all two-group results with R-generated expected values."""
    titles, rows = _load_input()
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    assert len(expected["cases"]) >= 20

    for case in expected["cases"]:
        params = TwoGroupParams(**case["params"])
        kind = case["expected_kind"]
        result = compute_two_group(
            TwoGroupInput(
                table_id=11,
                table_name="Two-group golden data",
                kind=kind,
                columns=_columns(titles, kind),
                rows=rows,
            ),
            params,
        )
        label = case["name"]
        assert result.table_id == 11
        assert result.table_name == "Two-group golden data"
        assert result.kind == kind
        assert result.params == params
        json.dumps(result.model_dump(), allow_nan=False)
        assert result.groups, f"{label}: groups missing"

        for role, actual_group, want_group in (
            ("group_a", result.group_a, case["group_a"]),
            ("group_b", result.group_b, case["group_b"]),
        ):
            prefix = f"{label}.{role}"
            assert actual_group.title == want_group["title"], f"{prefix}: title"
            assert actual_group.column_indices == want_group["column_indices"]
            assert actual_group.n == want_group["n"], f"{prefix}: n"
            assert actual_group.missing == want_group["missing"], f"{prefix}: missing"
            assert actual_group.non_numeric == want_group["non_numeric"]
            _assert_close(actual_group.mean, want_group["mean"], label=f"{prefix}.mean")
            _assert_close(actual_group.sd, want_group["sd"], label=f"{prefix}.sd")
            _assert_close(actual_group.median, want_group["median"], label=f"{prefix}.median")
            _check_normality(
                actual_group.normality, want_group["normality"], label=f"{prefix}.normality"
            )
            assert all(isinstance(note, str) for note in actual_group.notes)

        want_paired = case["paired"]
        if want_paired is None:
            assert result.paired is None, f"{label}: unexpected paired details"
        else:
            assert result.paired is not None, f"{label}: missing paired details"
            paired = result.paired
            for field in (
                "total_rows",
                "pairs_used",
                "excluded_rows",
                "excluded_missing_cells",
                "excluded_non_numeric_cells",
            ):
                assert getattr(paired, field) == want_paired[field], f"{label}.{field}"
            for field in ("mean_difference", "sd_difference", "median_difference"):
                _assert_close(
                    getattr(paired, field),
                    want_paired[field],
                    label=f"{label}.{field}",
                )
            _check_normality(
                paired.normality, want_paired["normality"], label=f"{label}.paired.normality"
            )

        actual_test = result.test
        want_test = case["test"]
        prefix = f"{label}.test"
        assert actual_test.available is want_test["available"], f"{prefix}: availability"
        if not want_test["available"]:
            assert actual_test.statistic is None, f"{prefix}: statistic"
            assert actual_test.p_value is None, f"{prefix}: p_value"
            assert actual_test.note, f"{prefix}: note"
        else:
            for field, tolerance_key in (
                ("statistic", "statistic"),
                ("df", "df"),
                ("p_value", "p_value"),
                ("estimate", "estimate"),
                ("ci_lower", "ci_lower"),
                ("ci_upper", "ci_upper"),
                ("achieved_confidence_level", "achieved_confidence_level"),
                ("effect_size", "effect_size"),
                ("z", "z"),
            ):
                _assert_close(
                    getattr(actual_test, field),
                    want_test[tolerance_key],
                    label=f"{prefix}.{field}",
                )
            assert actual_test.ci_method == want_test["ci_method"], f"{prefix}: ci_method"
            assert actual_test.method == want_test["method"], f"{prefix}: method"
            assert actual_test.zeros == want_test["zeros"], f"{prefix}: zeros"
            assert actual_test.ties is want_test["ties"], f"{prefix}: ties"
            assert actual_test.n_used == want_test["n_used"], f"{prefix}: n_used"
            assert actual_test.p_value is not None
            assert 0.0 <= actual_test.p_value <= 1.0
            assert actual_test.note is None or isinstance(actual_test.note, str)

        assert result.checks, f"{label}: checklist missing"
        assert any(check.name == "Numeric data" for check in result.checks)
        assert all(check.detail for check in result.checks)
        assert result.summary
