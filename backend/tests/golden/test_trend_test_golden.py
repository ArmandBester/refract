from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

import pytest

from app.stats.common import NormalityTest
from app.stats.trend_test import (
    TrendTestColumn,
    TrendTestInput,
    TrendTestParams,
    compute_trend_test,
)

GOLDEN_DIR = Path(__file__).parent / "trend_test"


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
) -> TrendTestInput:
    input_columns = expected_case["input_columns"]
    source_indices = [int(column["source_index"]) for column in input_columns]
    columns = [
        TrendTestColumn(
            title=str(column["title"]),
            role="value",
            group=column["group"],
        )
        for column in input_columns
    ]
    remapped_rows = [[row[source_index] for source_index in source_indices] for row in rows]
    return TrendTestInput(
        table_id=17,
        table_name="Trend test golden data",
        kind=expected_case["expected_kind"],
        columns=columns,
        rows=remapped_rows,
    )


def test_trend_test_golden_against_r() -> None:
    """Compare trend test results with base R formulas."""
    rows = _load_input()
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    assert len(expected["cases"]) >= 12

    for case in expected["cases"]:
        params = TrendTestParams(**case["params"])
        result = compute_trend_test(_build_input(case, rows), params)
        label = case["name"]
        assert result.table_id == 17
        assert result.table_name == "Trend test golden data"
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
        _assert_close(anova.mse, want_anova["mse"], label=f"{label}.anova.mse")
        for field in ("df", "total_n", "num_groups"):
            assert getattr(anova, field) == want_anova[field], f"{label}: anova.{field}"
        if want_anova["note"] is None:
            assert anova.note is None
            assert anova.mse is not None and anova.mse > 0.0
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

        want_trend = case["trend"]
        trend = result.trend
        assert trend.available is want_trend["available"], f"{label}: trend.available"
        for field in (
            "slope",
            "standard_error",
            "t_statistic",
            "df",
            "p_value",
            "rejected",
            "ci_lower",
            "ci_upper",
            "r_squared",
            "ss_linear",
        ):
            actual_value = getattr(trend, field)
            expected_value = want_trend[field]
            if isinstance(expected_value, bool) or expected_value is None:
                assert actual_value == expected_value, f"{label}.trend.{field}"
            elif isinstance(expected_value, int):
                assert actual_value == expected_value, f"{label}.trend.{field}"
            else:
                _assert_close(actual_value, expected_value, label=f"{label}.trend.{field}")
        if not want_trend["available"]:
            assert trend.note
        else:
            assert trend.note is None
            assert trend.p_value is not None and 0.0 <= trend.p_value <= 1.0
            assert trend.ci_lower is not None and trend.ci_upper is not None
            assert trend.slope is not None and trend.ci_lower <= trend.slope <= trend.ci_upper

        want_linearity = case["linearity"]
        linearity = result.linearity
        assert linearity.available is want_linearity["available"], f"{label}: linearity.available"
        for field in ("ss", "df", "f_statistic", "p_value", "rejected"):
            actual_value = getattr(linearity, field)
            expected_value = want_linearity[field]
            if isinstance(expected_value, bool) or expected_value is None:
                assert actual_value == expected_value, f"{label}.linearity.{field}"
            elif isinstance(expected_value, int):
                assert actual_value == expected_value, f"{label}.linearity.{field}"
            else:
                _assert_close(actual_value, expected_value, label=f"{label}.linearity.{field}")
        if not want_linearity["available"]:
            assert linearity.note
        else:
            assert linearity.note is None
            assert linearity.p_value is not None and 0.0 <= linearity.p_value <= 1.0

        assert result.checks, f"{label}: checklist missing"
        names = [check.name for check in result.checks]
        assert "Numeric data" in names
        assert "At least 2 numeric values per group" in names
        assert "Approximately normal data" in names
        assert "Homogeneity of variance" in names
        assert "Linear trend model" in names
        assert all(check.detail for check in result.checks)
        assert "trend test" in result.summary
