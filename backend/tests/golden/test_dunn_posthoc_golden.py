from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

import pytest

from app.stats.dunn import (
    DunnPosthocColumn,
    DunnPosthocInput,
    DunnPosthocParams,
    compute_dunn_posthoc,
)

GOLDEN_DIR = Path(__file__).parent / "dunn_posthoc"


def _load_input() -> list[list[str | None]]:
    with (GOLDEN_DIR / "input.csv").open(newline="", encoding="utf-8") as handle:
        rows = list(csv.reader(handle))
    return [[cell if cell != "" else None for cell in row] for row in rows[1:]]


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


def _build_input(
    expected_case: dict[str, Any],
    rows: list[list[str | None]],
) -> DunnPosthocInput:
    input_columns = expected_case["input_columns"]
    source_indices = [int(column["source_index"]) for column in input_columns]
    columns = [
        DunnPosthocColumn(
            title=str(column["title"]),
            role="value",
            group=column["group"],
        )
        for column in input_columns
    ]
    remapped_rows = [[row[source_index] for source_index in source_indices] for row in rows]
    return DunnPosthocInput(
        table_id=15,
        table_name="Dunn golden data",
        kind=expected_case["expected_kind"],
        columns=columns,
        rows=remapped_rows,
    )


def test_dunn_posthoc_golden_against_r() -> None:
    """Compare Dunn post-hoc results with dunn.test and base R p.adjust values."""
    rows = _load_input()
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    assert len(expected["cases"]) >= 10

    for case in expected["cases"]:
        params = DunnPosthocParams(**case["params"])
        result = compute_dunn_posthoc(_build_input(case, rows), params)
        label = case["name"]
        assert result.table_id == 15
        assert result.table_name == "Dunn golden data"
        assert result.kind == case["expected_kind"]
        assert result.params == params
        json.dumps(result.model_dump(), allow_nan=False)

        assert [
            (group.group_index, group.title, group.column_indices) for group in result.groups
        ] == [
            (group["group_index"], group["title"], group["column_indices"])
            for group in case["groups"]
        ], f"{label}: groups"

        assert len(result.group_summaries) == len(case["group_summaries"])
        for actual_group, want_group in zip(
            result.group_summaries, case["group_summaries"], strict=True
        ):
            prefix = f"{label}.group[{want_group['group_index']}]"
            for field in (
                "group_index",
                "title",
                "column_indices",
                "n",
                "missing",
                "non_numeric",
            ):
                assert getattr(actual_group, field) == want_group[field], f"{prefix}.{field}"
            for field in ("mean", "sd", "median", "rank_sum", "mean_rank"):
                _assert_close(
                    getattr(actual_group, field),
                    want_group[field],
                    label=f"{prefix}.{field}",
                )
            assert all(isinstance(note, str) for note in actual_group.notes)

        assert result.total_n == case["total_n"], f"{label}: total_n"
        assert result.num_groups == case["num_groups"], f"{label}: num_groups"
        assert result.ties_present is case["ties_present"], f"{label}: ties_present"
        _assert_close(result.tie_correction, case["tie_correction"], label=f"{label}.ties")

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
                "raw_rejected",
                "rejected",
            ):
                assert getattr(actual, field) == want[field], f"{prefix}.{field}"
            for field in (
                "z_value",
                "p_value",
                "adjusted_p_value",
                "mean_rank_difference",
            ):
                _assert_close(
                    getattr(actual, field),
                    want[field],
                    label=f"{prefix}.{field}",
                )
            if not want["available"]:
                assert actual.note, f"{prefix}: note"
            else:
                assert actual.note is None
                assert actual.z_value is not None
                assert actual.p_value is not None
                assert 0.0 <= actual.p_value <= 1.0
                assert actual.adjusted_p_value is not None
                assert 0.0 <= actual.adjusted_p_value <= 1.0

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
        names = [check.name for check in result.checks]
        assert "Numeric data" in names
        assert "At least 1 numeric value per group" in names
        assert "Nonzero rank variability" in names
        assert "Distribution shape" in names
        assert "Multiple-comparison control" in names
        assert all(check.detail for check in result.checks)
        assert "Dunn" in result.summary
