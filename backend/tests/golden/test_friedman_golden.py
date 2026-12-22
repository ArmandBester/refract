from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

import pytest

from app.stats.common import NormalityTest
from app.stats.friedman import (
    FriedmanColumn,
    FriedmanInput,
    FriedmanParams,
    compute_friedman,
)

GOLDEN_DIR = Path(__file__).parent / "friedman"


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


def _build_input(expected_case: dict[str, Any], rows: list[list[str | None]]) -> FriedmanInput:
    input_columns = expected_case["input_columns"]
    source_indices = [int(column["source_index"]) for column in input_columns]
    columns = [
        FriedmanColumn(
            title=str(column["title"]),
            role="value",
            group=column["group"],
        )
        for column in input_columns
    ]
    remapped_rows = [[row[source_index] for source_index in source_indices] for row in rows]
    return FriedmanInput(
        table_id=14,
        table_name="Friedman golden data",
        kind=expected_case["expected_kind"],
        columns=columns,
        rows=remapped_rows,
    )


def test_friedman_golden_against_r() -> None:
    """Compare Friedman results with R-generated values."""
    _, rows = _load_input()
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    assert len(expected["cases"]) >= 10

    for case in expected["cases"]:
        params = FriedmanParams(**case["params"])
        result = compute_friedman(_build_input(case, rows), params)
        label = case["name"]
        assert result.table_id == 14
        assert result.table_name == "Friedman golden data"
        assert result.kind == case["expected_kind"]
        assert result.params == params
        json.dumps(result.model_dump(), allow_nan=False)

        assert [
            (group.group_index, group.title, group.column_index) for group in result.groups
        ] == [
            (group["group_index"], group["title"], group["column_index"])
            for group in case["groups"]
        ], f"{label}: groups"

        # Blocks.
        want_blocks = case["blocks"]
        assert result.blocks.total_rows == want_blocks["total_rows"]
        assert result.blocks.blocks_used == want_blocks["blocks_used"]
        assert result.blocks.excluded_rows == want_blocks["excluded_rows"]
        assert result.blocks.excluded_missing_cells == want_blocks["excluded_missing_cells"]
        assert result.blocks.excluded_non_numeric_cells == want_blocks["excluded_non_numeric_cells"]

        assert len(result.block_summaries) == want_blocks["blocks_used"]
        for actual_block, want_block in zip(
            result.block_summaries, case["block_summaries"], strict=True
        ):
            prefix = f"{label}.block[{want_block['row_index']}]"
            assert actual_block.row_index == want_block["row_index"], f"{prefix}.row_index"
            assert actual_block.tied is want_block["tied"], f"{prefix}.tied"
            assert len(actual_block.ranks) == len(want_block["ranks"])
            for actual_rank, want_rank in zip(actual_block.ranks, want_block["ranks"], strict=True):
                assert actual_rank == pytest.approx(want_rank, rel=1e-7, abs=1e-9)

        assert len(result.group_summaries) == len(case["group_summaries"])
        for actual_group, want_group in zip(
            result.group_summaries, case["group_summaries"], strict=True
        ):
            prefix = f"{label}.group[{want_group['group_index']}]"
            for field in (
                "group_index",
                "title",
                "column_index",
                "n",
                "missing",
                "non_numeric",
            ):
                assert getattr(actual_group, field) == want_group[field], f"{prefix}.{field}"
            for field in (
                "mean",
                "sd",
                "median",
                "q1",
                "q3",
                "iqr",
                "rank_sum",
                "mean_rank",
            ):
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
            assert all(isinstance(note, str) for note in actual_group.notes)

        want_omnibus = case["omnibus"]
        omnibus = result.omnibus
        assert omnibus.available is want_omnibus["available"], f"{label}: available"
        assert omnibus.df == want_omnibus["df"], f"{label}: df"
        assert omnibus.total_blocks == want_omnibus["total_blocks"], f"{label}: total_blocks"
        assert omnibus.num_groups == want_omnibus["num_groups"], f"{label}: num_groups"
        assert omnibus.ties_present is want_omnibus["ties_present"], f"{label}: ties_present"
        for field in ("statistic", "p_value", "tie_correction", "kendall_w"):
            _assert_close(
                getattr(omnibus, field),
                want_omnibus[field],
                label=f"{label}.omnibus.{field}",
            )
        if not want_omnibus["available"]:
            assert omnibus.note
        else:
            assert omnibus.note is None
            assert omnibus.statistic is not None
            assert omnibus.p_value is not None
            assert 0.0 <= omnibus.p_value <= 1.0
            if omnibus.kendall_w is not None:
                assert 0.0 <= omnibus.kendall_w <= 1.0

        assert result.checks, f"{label}: checklist missing"
        assert all(check.detail for check in result.checks)
        assert result.summary
