from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

import pytest

from app.stats.repeated_measures_simple_effects import (
    RepeatedMeasuresSimpleEffectsColumn,
    RepeatedMeasuresSimpleEffectsInput,
    RepeatedMeasuresSimpleEffectsParams,
    compute_repeated_measures_simple_effects,
)

GOLDEN_DIR = Path(__file__).parent / "repeated_measures_simple_effects"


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
    abs_: float = 1e-8,
) -> None:
    if expected is None:
        assert actual is None, f"{label}: expected None, got {actual!r}"
        return
    assert actual is not None, f"{label}: expected {expected!r}, got None"
    assert actual == pytest.approx(expected, rel=rel, abs=abs_), (
        f"{label}: expected {expected!r}, got {actual!r}"
    )


def _build_input(
    expected_case: dict[str, Any], rows: list[list[str | None]]
) -> RepeatedMeasuresSimpleEffectsInput:
    input_columns = expected_case["input_columns"]
    source_indices = [int(column["source_index"]) for column in input_columns]
    columns = [
        RepeatedMeasuresSimpleEffectsColumn(
            title=str(column["title"]),
            role="value",
            group=column["group"],
        )
        for column in input_columns
    ]
    remapped_rows = [[row[source_index] for source_index in source_indices] for row in rows]
    return RepeatedMeasuresSimpleEffectsInput(
        table_id=34,
        table_name="Repeated-measures simple-effects golden data",
        kind=expected_case["expected_kind"],
        columns=columns,
        rows=remapped_rows,
    )


def test_repeated_measures_simple_effects_golden_against_r() -> None:
    """Compare repeated-measures simple effects and comparisons with base R/emmeans."""
    rows = _load_input()
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    assert len(expected["cases"]) >= 10

    for case in expected["cases"]:
        params = RepeatedMeasuresSimpleEffectsParams(**case["params"])
        result = compute_repeated_measures_simple_effects(_build_input(case, rows), params)
        label = case["name"]
        assert result.table_id == 34
        assert result.kind == case["expected_kind"]
        assert result.params == params
        json.dumps(result.model_dump(), allow_nan=False)

        assert result.factor_a_levels == case["factor_a_levels"], f"{label}: factor A"
        assert result.factor_b_levels == case["factor_b_levels"], f"{label}: factor B"
        assert [
            (group.factor_a_index, group.title, group.column_indices) for group in result.groups
        ] == [
            (group["factor_a_index"], group["title"], group["column_indices"])
            for group in case["groups"]
        ], f"{label}: groups"

        want_rows = case["rows"]
        for field in (
            "total_rows",
            "subjects_used",
            "excluded_rows",
            "excluded_missing_cells",
            "excluded_non_numeric_cells",
        ):
            assert getattr(result.rows, field) == want_rows[field], f"{label}: rows.{field}"
        for actual_group, want_group in zip(result.rows.groups, want_rows["groups"], strict=True):
            prefix = f"{label}.rows.group[{want_group['factor_a_index']}]"
            for field in (
                "factor_a_index",
                "title",
                "total_rows",
                "subjects_used",
                "excluded_rows",
                "excluded_missing_cells",
                "excluded_non_numeric_cells",
            ):
                assert getattr(actual_group, field) == want_group[field], f"{prefix}.{field}"

        assert len(result.simple_effects_b) == len(case["simple_effects_b"])
        for actual, want in zip(result.simple_effects_b, case["simple_effects_b"], strict=True):
            prefix = f"{label}.simple_effects_b[{want['factor_a_level']}]"
            for field in ("factor_a_index", "factor_a_level", "available", "n", "df1", "df2"):
                assert getattr(actual, field) == want[field], f"{prefix}.{field}"
            for field in (
                "ss_between",
                "ss_error",
                "statistic",
                "p_value",
                "partial_eta_squared",
            ):
                _assert_close(getattr(actual, field), want[field], label=f"{prefix}.{field}")
            if want["note"] is None:
                assert actual.note is None, f"{prefix}.note"
            else:
                assert actual.note, f"{prefix}.note"
            if actual.p_value is not None:
                assert 0.0 <= actual.p_value <= 1.0

        assert len(result.simple_effects_a) == len(case["simple_effects_a"])
        for actual, want in zip(result.simple_effects_a, case["simple_effects_a"], strict=True):
            prefix = f"{label}.simple_effects_a[{want['factor_b_level']}]"
            for field in ("factor_b_index", "factor_b_level", "available", "n_total", "df1", "df2"):
                assert getattr(actual, field) == want[field], f"{prefix}.{field}"
            for field in (
                "ss_between",
                "ss_error",
                "statistic",
                "p_value",
                "partial_eta_squared",
            ):
                _assert_close(getattr(actual, field), want[field], label=f"{prefix}.{field}")
            if want["note"] is None:
                assert actual.note is None, f"{prefix}.note"
            else:
                assert actual.note, f"{prefix}.note"

        assert len(result.within_comparisons) == len(case["within_comparisons"])
        for actual, want in zip(result.within_comparisons, case["within_comparisons"], strict=True):
            prefix = (
                f"{label}.within[{want['factor_a_level']}:"
                f"{want['factor_b_a_level']}-{want['factor_b_b_level']}]"
            )
            for field in (
                "factor_a_index",
                "factor_a_level",
                "factor_b_a_index",
                "factor_b_b_index",
                "factor_b_a_level",
                "factor_b_b_level",
                "available",
                "n_pairs",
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
                "effect_size_ci_lower",
                "effect_size_ci_upper",
            ):
                _assert_close(getattr(actual, field), want[field], label=f"{prefix}.{field}")
            assert actual.rejected is want["rejected"], f"{prefix}.rejected"
            if want["note"] is None:
                assert actual.note is None, f"{prefix}.note"
            else:
                assert actual.note, f"{prefix}.note"

        assert len(result.between_comparisons) == len(case["between_comparisons"])
        for actual, want in zip(
            result.between_comparisons, case["between_comparisons"], strict=True
        ):
            prefix = (
                f"{label}.between[{want['factor_b_level']}:"
                f"{want['factor_a_a_level']}-{want['factor_a_b_level']}]"
            )
            for field in (
                "factor_b_index",
                "factor_b_level",
                "factor_a_a_index",
                "factor_a_b_index",
                "factor_a_a_level",
                "factor_a_b_level",
                "available",
                "n_a",
                "n_b",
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
                "effect_size_ci_lower",
                "effect_size_ci_upper",
            ):
                _assert_close(getattr(actual, field), want[field], label=f"{prefix}.{field}")
            assert actual.rejected is want["rejected"], f"{prefix}.rejected"
            if want["note"] is None:
                assert actual.note is None, f"{prefix}.note"
            else:
                assert actual.note, f"{prefix}.note"

        assert result.checks, f"{label}: checklist missing"
        assert all(check.detail for check in result.checks)
        assert result.summary
