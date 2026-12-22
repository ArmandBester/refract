from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

import pytest

from app.stats.common import NormalityTest
from app.stats.dunnett import (
    DunnettColumn,
    DunnettInput,
    DunnettParams,
    compute_dunnett,
)

GOLDEN_DIR = Path(__file__).parent / "dunnett"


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
) -> DunnettInput:
    input_columns = expected_case["input_columns"]
    source_indices = [int(column["source_index"]) for column in input_columns]
    columns = [
        DunnettColumn(
            title=str(column["title"]),
            role="value",
            group=column["group"],
        )
        for column in input_columns
    ]
    remapped_rows = [[row[source_index] for source_index in source_indices] for row in rows]
    return DunnettInput(
        table_id=18,
        table_name="Dunnett golden data",
        kind=expected_case["expected_kind"],
        columns=columns,
        rows=remapped_rows,
    )


def test_dunnett_golden_against_r() -> None:
    """Compare Dunnett results with R multcomp glht(..., mcp(g = "Dunnett"))."""
    rows = _load_input()
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    assert len(expected["cases"]) >= 12

    for case in expected["cases"]:
        params = DunnettParams(**case["params"])
        result = compute_dunnett(_build_input(case, rows), params)
        label = case["name"]
        assert result.table_id == 18
        assert result.table_name == "Dunnett golden data"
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
        # R multcomp's critical value uses mvtnorm's randomized default
        # integration tolerance; Refract uses deterministic quadrature (see
        # docs/stats/dunnett.md), so use a slightly looser tolerance here.
        _assert_close(
            anova.d_critical,
            want_anova["d_critical"],
            label=f"{label}.anova.d_critical",
            rel=2e-3,
            abs_=2e-4,
        )
        for field in ("df", "total_n", "num_groups"):
            assert getattr(anova, field) == want_anova[field], f"{label}: anova.{field}"
        if want_anova["note"] is None:
            assert anova.note is None
            assert anova.mse is not None and anova.mse > 0.0
            assert anova.d_critical is not None and anova.d_critical > 0.0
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
                "group_index",
                "group_title",
                "control_group_index",
                "control_group_title",
                "available",
                "rejected",
            ):
                assert getattr(actual, field) == want[field], f"{prefix}.{field}"
            for field in (
                "mean_difference",
                "standard_error",
                "t_statistic",
                "p_value",
                "ci_lower",
                "ci_upper",
            ):
                # R multcomp uses mvtnorm's randomized integration with default
                # tolerance; far-tail p-values and simultaneous confidence limits
                # differ from Refract's deterministic quadrature by up to about
                # this tolerance (see docs/stats/dunnett.md).
                if field in ("ci_lower", "ci_upper"):
                    rel, abs_ = 2e-3, 2e-4
                elif field == "p_value":
                    rel, abs_ = 5e-4, 3e-5
                else:
                    rel, abs_ = 1e-7, 1e-9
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
                        "t_statistic",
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
                assert actual.t_statistic is not None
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
        assert "Dunnett" in result.summary
