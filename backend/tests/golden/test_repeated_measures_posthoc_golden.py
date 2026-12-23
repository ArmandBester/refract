from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

import pytest

from app.stats.common import NormalityTest
from app.stats.repeated_measures_posthoc import (
    RepeatedMeasuresPosthocColumn,
    RepeatedMeasuresPosthocInput,
    RepeatedMeasuresPosthocParams,
    compute_repeated_measures_posthoc,
)

GOLDEN_DIR = Path(__file__).parent / "repeated_measures_posthoc"


def _load_input() -> tuple[list[str], list[list[str | None]]]:
    with (GOLDEN_DIR / "input.csv").open(newline="", encoding="utf-8") as handle:
        rows = list(csv.reader(handle))
    data: list[list[str | None]] = [
        [cell if cell != "" else None for cell in row] for row in rows[1:]
    ]
    return rows[0], data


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


def _build_input(
    expected_case: dict[str, Any], rows: list[list[str | None]]
) -> RepeatedMeasuresPosthocInput:
    input_columns = expected_case["input_columns"]
    source_indices = [int(column["source_index"]) for column in input_columns]
    columns = [
        RepeatedMeasuresPosthocColumn(
            title=str(column["title"]),
            role="value",
            group=column["group"],
        )
        for column in input_columns
    ]
    remapped_rows = [[row[source_index] for source_index in source_indices] for row in rows]
    return RepeatedMeasuresPosthocInput(
        table_id=16,
        table_name="Repeated-measures post-hoc golden data",
        kind=expected_case["expected_kind"],
        columns=columns,
        rows=remapped_rows,
    )


def test_repeated_measures_posthoc_golden_against_r() -> None:
    """Compare repeated-measures post-hoc results with R-generated values."""
    _, rows = _load_input()
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    assert len(expected["cases"]) >= 4

    for case in expected["cases"]:
        params = RepeatedMeasuresPosthocParams(**case["params"])
        result = compute_repeated_measures_posthoc(_build_input(case, rows), params)
        label = case["name"]
        assert result.table_id == 16
        assert result.table_name == "Repeated-measures post-hoc golden data"
        assert result.kind == case["expected_kind"]
        assert result.params == params
        json.dumps(result.model_dump(), allow_nan=False)

        assert [
            (group.group_index, group.title, group.column_index) for group in result.groups
        ] == [
            (group["group_index"], group["title"], group["column_index"])
            for group in case["groups"]
        ], f"{label}: groups"

        assert len(result.group_summaries) == len(case["group_summaries"])
        for actual_group, want_group in zip(
            result.group_summaries, case["group_summaries"], strict=True
        ):
            prefix = f"{label}.group[{want_group['group_index']}]"
            for field in ("group_index", "title", "column_index", "n", "missing", "non_numeric"):
                assert getattr(actual_group, field) == want_group[field], f"{prefix}.{field}"
            for field in ("mean", "sd", "median"):
                _assert_close(
                    getattr(actual_group, field),
                    want_group[field],
                    label=f"{prefix}.{field}",
                )
            _check_normality(
                actual_group.normality,
                want_group["normality"],
                label=f"{prefix}.normality",
            )

        assert len(result.comparisons) == len(case["comparisons"])
        for actual, want in zip(result.comparisons, case["comparisons"], strict=True):
            prefix = f"{label}.comparison[{want['comparison_index']}]"
            for field in (
                "comparison_index",
                "group_a_index",
                "group_b_index",
                "group_a_title",
                "group_b_title",
                "available",
                "n_pairs",
                "raw_rejected",
                "rejected",
            ):
                assert getattr(actual, field) == want[field], f"{prefix}.{field}"
            for field in (
                "mean_difference",
                "ci_lower",
                "ci_upper",
                "statistic",
                "df",
                "p_value",
                "p_adjusted",
                "effect_size",
            ):
                _assert_close(
                    getattr(actual, field),
                    want[field],
                    label=f"{prefix}.{field}",
                )
            if not want["available"]:
                assert actual.note, f"{prefix}: note"
            else:
                assert actual.note is None or isinstance(actual.note, str)
                assert actual.p_value is not None
                assert 0.0 <= actual.p_value <= 1.0
                assert actual.p_adjusted is not None
                assert 0.0 <= actual.p_adjusted <= 1.0

        want_adjustment = case["adjustment"]
        adjustment = result.adjustment
        assert adjustment.method == want_adjustment["method"], f"{label}: adjustment.method"
        for field in (
            "total_comparisons",
            "family_size",
            "raw_rejections",
            "adjusted_rejections",
        ):
            assert getattr(adjustment, field) == want_adjustment[field], (
                f"{label}: adjustment.{field}"
            )

        assert result.checks, f"{label}: checklist missing"
        assert any(check.name == "Numeric data" for check in result.checks)
        assert all(check.detail for check in result.checks)
        assert result.summary
