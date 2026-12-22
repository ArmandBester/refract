from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

import pytest

from app.stats.common import NormalityTest
from app.stats.one_way_anova import (
    OneWayAnovaColumn,
    OneWayAnovaInput,
    OneWayAnovaParams,
    compute_one_way_anova,
)

GOLDEN_DIR = Path(__file__).parent / "one_way_anova"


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


def _build_input(
    expected_case: dict[str, Any],
    titles: list[str],
    rows: list[list[str | None]],
) -> OneWayAnovaInput:
    input_columns = expected_case["input_columns"]
    source_indices = [int(column["source_index"]) for column in input_columns]
    columns = [
        OneWayAnovaColumn(
            title=str(column["title"]),
            role="value",
            group=column["group"],
        )
        for column in input_columns
    ]
    remapped_rows = [[row[source_index] for source_index in source_indices] for row in rows]
    return OneWayAnovaInput(
        table_id=13,
        table_name="One-way ANOVA golden data",
        kind=expected_case["expected_kind"],
        columns=columns,
        rows=remapped_rows,
    )


def test_one_way_anova_golden_against_r() -> None:
    """Compare ordinary and Welch ANOVA results with R-generated values."""
    titles, rows = _load_input()
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    assert len(expected["cases"]) >= 10

    for case in expected["cases"]:
        params = OneWayAnovaParams(**case["params"])
        result = compute_one_way_anova(_build_input(case, titles, rows), params)
        label = case["name"]
        assert result.table_id == 13
        assert result.table_name == "One-way ANOVA golden data"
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

        want_omnibus = case["omnibus"]
        omnibus = result.omnibus
        assert omnibus.available is want_omnibus["available"], f"{label}: available"
        assert omnibus.method == want_omnibus["method"], f"{label}: method"
        for field in (
            "statistic",
            "df1",
            "df2",
            "p_value",
            "ss_between",
            "ss_within",
            "ss_total",
            "ms_between",
            "ms_within",
            "eta_squared",
            "omega_squared",
        ):
            _assert_close(
                getattr(omnibus, field),
                want_omnibus[field],
                label=f"{label}.omnibus.{field}",
            )
        if not want_omnibus["available"]:
            assert omnibus.note
        else:
            assert omnibus.p_value is not None
            assert 0.0 <= omnibus.p_value <= 1.0
            assert omnibus.statistic is not None
            assert omnibus.statistic >= 0.0
            if omnibus.eta_squared is not None:
                assert 0.0 <= omnibus.eta_squared <= 1.0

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
        if want_homogeneity["available"]:
            assert homogeneity.p_value is not None
            assert 0.0 <= homogeneity.p_value <= 1.0
        else:
            assert homogeneity.note

        assert result.checks, f"{label}: checklist missing"
        assert any(check.name == "Numeric data" for check in result.checks)
        assert any(check.name == "Approximately normal data" for check in result.checks)
        assert all(check.detail for check in result.checks)
        assert result.summary
