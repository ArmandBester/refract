from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

import pytest

from app.stats.common import NormalityTest
from app.stats.newman_keuls import (
    NewmanKeulsColumn,
    NewmanKeulsInput,
    NewmanKeulsParams,
    compute_newman_keuls,
)

GOLDEN_DIR = Path(__file__).parent / "newman_keuls"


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
) -> NewmanKeulsInput:
    input_columns = expected_case["input_columns"]
    source_indices = [int(column["source_index"]) for column in input_columns]
    columns = [
        NewmanKeulsColumn(
            title=str(column["title"]),
            role="value",
            group=column["group"],
        )
        for column in input_columns
    ]
    remapped_rows = [[row[source_index] for source_index in source_indices] for row in rows]
    return NewmanKeulsInput(
        table_id=16,
        table_name="Newman-Keuls golden data",
        kind=expected_case["expected_kind"],
        columns=columns,
        rows=remapped_rows,
    )


def test_newman_keuls_golden_against_r() -> None:
    """Compare Newman-Keuls results with base R Newman-KeulsHSD() and qtukey() values."""
    rows = _load_input()
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    assert len(expected["cases"]) >= 12

    for case in expected["cases"]:
        params = NewmanKeulsParams(**case["params"])
        result = compute_newman_keuls(_build_input(case, rows), params)
        label = case["name"]
        assert result.table_id == 16
        assert result.table_name == "Newman-Keuls golden data"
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
            assert all(isinstance(note, str) for note in actual_group.notes)

        want_anova = case["anova"]
        anova = result.anova
        assert anova.available is want_anova["available"], f"{label}: anova.available"
        for field in ("mse", "q_critical"):
            _assert_close(
                getattr(anova, field),
                want_anova[field],
                label=f"{label}.anova.{field}",
            )
        for field in ("df", "total_n", "num_groups"):
            assert getattr(anova, field) == want_anova[field], f"{label}: anova.{field}"
        if want_anova["note"] is None:
            assert anova.note is None
            assert anova.mse is not None and anova.mse > 0.0
            assert anova.q_critical is not None and anova.q_critical > 0.0
        else:
            assert anova.note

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
                "q_statistic",
                "p_value",
                "ci_lower",
                "ci_upper",
            ):
                # R qtukey() and SciPy's studentized_range quantile differ by
                # about 5e-8 relative (see docs/stats/tukey-hsd.md), which is
                # visible near-zero confidence limits; use a slightly looser
                # tolerance for interval bounds.
                ci_tolerance = field in ("ci_lower", "ci_upper")
                _assert_close(
                    getattr(actual, field),
                    want[field],
                    label=f"{prefix}.{field}",
                    rel=1e-6 if ci_tolerance else 1e-7,
                    abs_=1e-7 if ci_tolerance else 1e-9,
                )
            if not want["available"]:
                assert actual.note
            else:
                assert actual.note is None
                assert actual.p_value is not None
                assert 0.0 <= actual.p_value <= 1.0
                assert actual.q_statistic is not None and actual.q_statistic >= 0.0
                assert actual.ci_lower is not None and actual.ci_upper is not None
                assert actual.mean_difference is not None
                assert actual.ci_lower <= actual.mean_difference <= actual.ci_upper
                assert actual.ci_lower < actual.ci_upper

        assert result.checks, f"{label}: checklist missing"
        names = [check.name for check in result.checks]
        assert "Numeric data" in names
        assert "At least 2 numeric values per group" in names
        assert "Approximately normal data" in names
        assert "Homogeneity of variance" in names
        assert "Multiple-comparison control" in names
        assert all(check.detail for check in result.checks)
        assert "Newman-Keuls" in result.summary
