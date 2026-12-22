from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

import pytest

from app.stats.nemenyi import (
    NemenyiColumn,
    NemenyiInput,
    NemenyiParams,
    compute_nemenyi,
)

GOLDEN_DIR = Path(__file__).parent / "nemenyi"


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


def _build_input(expected_case: dict[str, Any], rows: list[list[str | None]]) -> NemenyiInput:
    input_columns = expected_case["input_columns"]
    source_indices = [int(column["source_index"]) for column in input_columns]
    columns = [
        NemenyiColumn(
            title=str(column["title"]),
            role="value",
            group=column["group"],
        )
        for column in input_columns
    ]
    remapped_rows = [[row[source_index] for source_index in source_indices] for row in rows]
    return NemenyiInput(
        table_id=14,
        table_name="Nemenyi golden data",
        kind=expected_case["expected_kind"],
        columns=columns,
        rows=remapped_rows,
    )


def test_nemenyi_golden_against_r() -> None:
    """Compare Nemenyi results with R-generated values."""
    _, rows = _load_input()
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    assert len(expected["cases"]) >= 10

    for case in expected["cases"]:
        params = NemenyiParams(**case["params"])
        result = compute_nemenyi(_build_input(case, rows), params)
        label = case["name"]
        assert result.table_id == 14
        assert result.table_name == "Nemenyi golden data"
        assert result.kind == case["expected_kind"]
        assert result.params == params
        json.dumps(result.model_dump(), allow_nan=False)

        assert [
            (group.group_index, group.title, group.column_index) for group in result.groups
        ] == [
            (group["group_index"], group["title"], group["column_index"])
            for group in case["groups"]
        ], f"{label}: groups"

        want_blocks = case["blocks"]
        assert result.blocks.total_rows == want_blocks["total_rows"]
        assert result.blocks.blocks_used == want_blocks["blocks_used"]
        assert result.blocks.excluded_rows == want_blocks["excluded_rows"]
        assert result.blocks.excluded_missing_cells == want_blocks["excluded_missing_cells"]
        assert result.blocks.excluded_non_numeric_cells == want_blocks["excluded_non_numeric_cells"]

        assert len(result.group_summaries) == len(case["group_summaries"])
        for actual_group, want_group in zip(
            result.group_summaries, case["group_summaries"], strict=True
        ):
            prefix = f"{label}.group[{want_group['group_index']}]"
            for field in ("group_index", "title", "column_index", "n", "missing", "non_numeric"):
                assert getattr(actual_group, field) == want_group[field], f"{prefix}.{field}"
            for field in ("mean", "sd", "median", "rank_sum", "mean_rank"):
                _assert_close(
                    getattr(actual_group, field),
                    want_group[field],
                    label=f"{prefix}.{field}",
                )
            assert all(isinstance(note, str) for note in actual_group.notes)

        assert len(result.comparisons) == len(case["comparisons"])
        for actual_comparison, want_comparison in zip(
            result.comparisons, case["comparisons"], strict=True
        ):
            prefix = f"{label}.comparison[{want_comparison['comparison_index']}]"
            assert actual_comparison.comparison_index == want_comparison["comparison_index"]
            assert actual_comparison.group_a_index == want_comparison["group_a_index"]
            assert actual_comparison.group_b_index == want_comparison["group_b_index"]
            assert actual_comparison.group_a_title == want_comparison["group_a_title"]
            assert actual_comparison.group_b_title == want_comparison["group_b_title"]
            assert actual_comparison.available is want_comparison["available"]
            if want_comparison["available"]:
                for field in ("q_statistic", "p_value", "mean_rank_difference"):
                    _assert_close(
                        getattr(actual_comparison, field),
                        want_comparison[field],
                        label=f"{prefix}.{field}",
                    )
                assert actual_comparison.rejected is want_comparison["rejected"]
            else:
                assert actual_comparison.q_statistic is None
                assert actual_comparison.p_value is None
                assert actual_comparison.mean_rank_difference is None
                assert actual_comparison.rejected is None
                assert actual_comparison.note

        assert result.ties_present is case["ties_present"]
        assert result.num_groups == case["num_groups"]
        assert result.total_n == case["total_n"]

        assert result.checks
        assert all(check.detail for check in result.checks)
        assert result.summary
