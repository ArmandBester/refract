from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

import pytest

from app.stats.common import NormalityTest
from app.stats.repeated_measures_anova import (
    RepeatedMeasuresAnovaColumn,
    RepeatedMeasuresAnovaInput,
    RepeatedMeasuresAnovaParams,
    compute_repeated_measures_anova,
)

GOLDEN_DIR = Path(__file__).parent / "repeated_measures_anova"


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
    expected_case: dict[str, Any], rows: list[list[str | None]]
) -> RepeatedMeasuresAnovaInput:
    input_columns = expected_case["input_columns"]
    source_indices = [int(column["source_index"]) for column in input_columns]
    columns = [
        RepeatedMeasuresAnovaColumn(
            title=str(column["title"]),
            role="value",
            group=column["group"],
        )
        for column in input_columns
    ]
    remapped_rows = [[row[source_index] for source_index in source_indices] for row in rows]
    return RepeatedMeasuresAnovaInput(
        table_id=15,
        table_name="Repeated-measures golden data",
        kind=expected_case["expected_kind"],
        columns=columns,
        rows=remapped_rows,
    )


def test_repeated_measures_anova_golden_against_r() -> None:
    """Compare repeated-measures ANOVA results with R-generated values."""
    _, rows = _load_input()
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    assert len(expected["cases"]) >= 10

    for case in expected["cases"]:
        params = RepeatedMeasuresAnovaParams(**case["params"])
        result = compute_repeated_measures_anova(_build_input(case, rows), params)
        label = case["name"]
        assert result.table_id == 15
        assert result.table_name == "Repeated-measures golden data"
        assert result.kind == case["expected_kind"]
        assert result.params == params
        json.dumps(result.model_dump(), allow_nan=False)

        assert [
            (group.group_index, group.title, group.column_index) for group in result.groups
        ] == [
            (group["group_index"], group["title"], group["column_index"])
            for group in case["groups"]
        ], f"{label}: groups"

        want_rows = case["rows"]
        assert result.rows.total_rows == want_rows["total_rows"]
        assert result.rows.subjects_used == want_rows["subjects_used"]
        assert result.rows.excluded_rows == want_rows["excluded_rows"]
        assert result.rows.excluded_missing_cells == want_rows["excluded_missing_cells"]
        assert result.rows.excluded_non_numeric_cells == (want_rows["excluded_non_numeric_cells"])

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
            for field in ("mean", "sd", "median", "q1", "q3", "iqr"):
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

        assert len(result.effects) == len(case["effects"])
        for actual_effect, want_effect in zip(result.effects, case["effects"], strict=True):
            prefix = f"{label}.effect[{want_effect['source']}]"
            assert actual_effect.source == want_effect["source"], f"{prefix}.source"
            for field in ("df",):
                assert getattr(actual_effect, field) == want_effect[field], f"{prefix}.{field}"
            for field in ("ss", "ms", "statistic", "p_value", "partial_eta_squared"):
                _assert_close(
                    getattr(actual_effect, field),
                    want_effect[field],
                    label=f"{prefix}.{field}",
                )

        _check_normality(
            result.residual_normality,
            case["residual_normality"],
            label=f"{label}.residual_normality",
        )

        want_sphericity = case["sphericity"]
        sphericity = result.sphericity
        assert sphericity.available is want_sphericity["available"], (
            f"{label}: sphericity.available"
        )
        assert sphericity.mauchly_available is want_sphericity["mauchly_available"], (
            f"{label}: sphericity.mauchly_available"
        )
        assert sphericity.mauchly_df == want_sphericity["mauchly_df"], (
            f"{label}: sphericity.mauchly_df"
        )
        for field in (
            "mauchly_w",
            "mauchly_p_value",
            "greenhouse_geisser_epsilon",
            "greenhouse_geisser_df1",
            "greenhouse_geisser_df2",
            "greenhouse_geisser_p_value",
            "huynh_feldt_epsilon",
            "huynh_feldt_df1",
            "huynh_feldt_df2",
            "huynh_feldt_p_value",
        ):
            _assert_close(
                getattr(sphericity, field),
                want_sphericity[field],
                label=f"{label}.sphericity.{field}",
            )
        if want_sphericity["note"] is None:
            assert sphericity.note is None
        else:
            assert sphericity.note

        want_omnibus = case["omnibus"]
        omnibus = result.omnibus
        assert omnibus.available is want_omnibus["available"], f"{label}: available"
        assert omnibus.df1 == want_omnibus["df1"], f"{label}: df1"
        assert omnibus.df2 == want_omnibus["df2"], f"{label}: df2"
        assert omnibus.subjects == want_omnibus["subjects"], f"{label}: subjects"
        assert omnibus.num_groups == want_omnibus["num_groups"], f"{label}: num_groups"
        for field in ("statistic", "p_value", "partial_eta_squared"):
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
            if omnibus.partial_eta_squared is not None:
                assert 0.0 <= omnibus.partial_eta_squared <= 1.0

        assert result.checks, f"{label}: checklist missing"
        assert all(check.detail for check in result.checks)
        assert result.summary
