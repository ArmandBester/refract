from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

import pytest

from app.stats.common import NormalityTest
from app.stats.dunnett_t3 import (
    DunnettT3Column,
    DunnettT3Input,
    DunnettT3Params,
    compute_dunnett_t3,
)

GOLDEN_DIR = Path(__file__).parent / "dunnett_t3"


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


def _check_normality(actual: NormalityTest, expected: dict[str, Any], *, label: str) -> None:
    assert actual.available is expected["available"], f"{label}: availability"
    if expected["available"]:
        _assert_close(actual.statistic, expected["statistic"], label=f"{label}.statistic")
        _assert_close(actual.p_value, expected["p_value"], label=f"{label}.p_value")
    else:
        assert actual.statistic is None
        assert actual.p_value is None
        assert actual.note


def _build_input(
    expected_case: dict[str, Any],
    rows: list[list[str | None]],
) -> DunnettT3Input:
    input_columns = expected_case["input_columns"]
    source_indices = [int(column["source_index"]) for column in input_columns]
    columns = [
        DunnettT3Column(
            title=str(column["title"]),
            role="value",
            group=column["group"],
        )
        for column in input_columns
    ]
    remapped_rows = [[row[source_index] for source_index in source_indices] for row in rows]
    return DunnettT3Input(
        table_id=19,
        table_name="Dunnett T3 golden data",
        kind=expected_case["expected_kind"],
        columns=columns,
        rows=remapped_rows,
    )


def test_dunnett_t3_golden_against_r() -> None:
    """Compare Dunnett T3 results with base R formula values matching PMCMRplus."""
    rows = _load_input()
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    assert len(expected["cases"]) >= 12

    for case in expected["cases"]:
        params = DunnettT3Params(**case["params"])
        result = compute_dunnett_t3(_build_input(case, rows), params)
        label = case["name"]
        assert result.table_id == 19
        assert result.table_name == "Dunnett T3 golden data"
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
            for field in ("mean", "sd", "variance", "median"):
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

        want_homogeneity = case["homogeneity"]
        homogeneity = result.homogeneity
        assert homogeneity.available is want_homogeneity["available"], (
            f"{label}: homogeneity.available"
        )
        for field in ("statistic", "df", "p_value"):
            _assert_close(
                getattr(homogeneity, field),
                want_homogeneity[field],
                label=f"{label}.homogeneity.{field}",
            )
        if not want_homogeneity["available"]:
            assert homogeneity.note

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
                "rejected",
            ):
                assert getattr(actual, field) == want[field], f"{prefix}.{field}"
            for field in (
                "mean_difference",
                "standard_error",
                "df",
                "t_statistic",
                "t_critical",
                "p_value",
                "ci_lower",
                "ci_upper",
            ):
                rel, abs_ = (1e-6, 1e-8) if field == "p_value" else (1e-7, 1e-9)
                _assert_close(
                    getattr(actual, field),
                    want[field],
                    label=f"{prefix}.{field}",
                    rel=rel,
                    abs_=abs_,
                )
            if not want["available"]:
                assert actual.note
                assert all(
                    getattr(actual, field) is None
                    for field in (
                        "mean_difference",
                        "standard_error",
                        "df",
                        "t_statistic",
                        "t_critical",
                        "p_value",
                        "rejected",
                        "ci_lower",
                        "ci_upper",
                    )
                )
            else:
                assert actual.note is None
                assert actual.p_value is not None
                assert 0.0 <= actual.p_value <= 1.0
                assert actual.df is not None and actual.df > 0.0
                assert actual.t_critical is not None and actual.t_critical > 0.0
                assert actual.t_statistic is not None
                assert actual.ci_lower is not None and actual.ci_upper is not None
                assert actual.mean_difference is not None
                assert actual.ci_lower <= actual.mean_difference <= actual.ci_upper
                assert actual.ci_lower < actual.ci_upper

        assert result.checks, f"{label}: checklist missing"
        names = [check.name for check in result.checks]
        assert "Numeric data" in names
        assert "At least 2 numeric values per group" in names
        assert "Nonzero variance in each comparison" in names
        assert "Approximately normal data" in names
        assert "Homogeneity of variance" in names
        assert "Multiple-comparison control" in names
        assert all(check.detail for check in result.checks)
        assert "Dunnett T3" in result.summary
