from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from app.stats.repeated_measures_two_way_anova import (
    RepeatedMeasuresTwoWayAnovaColumn,
    RepeatedMeasuresTwoWayAnovaInput,
    RepeatedMeasuresTwoWayAnovaParams,
    compute_repeated_measures_two_way_anova,
)
from tests.golden.golden_checks import assert_close, assert_normality

GOLDEN_DIR = Path(__file__).parent / "repeated_measures_two_way_anova"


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
    assert_close(actual, expected, label=label, rtol=rel, atol=abs_)


def _build_input(
    expected_case: dict[str, Any], rows: list[list[str | None]]
) -> RepeatedMeasuresTwoWayAnovaInput:
    input_columns = expected_case["input_columns"]
    source_indices = [int(column["source_index"]) for column in input_columns]
    columns = [
        RepeatedMeasuresTwoWayAnovaColumn(
            title=str(column["title"]),
            role="value",
            group=column["group"],
        )
        for column in input_columns
    ]
    remapped_rows = [[row[source_index] for source_index in source_indices] for row in rows]
    return RepeatedMeasuresTwoWayAnovaInput(
        table_id=16,
        table_name="Repeated-measures two-way golden data",
        kind=expected_case["expected_kind"],
        columns=columns,
        rows=remapped_rows,
    )


def _check_normality(actual: Any, expected: dict[str, Any], *, label: str) -> None:
    assert_normality(
        actual,
        expected,
        label=label,
        rtol=1e-7,
        atol=1e-9,
        check_p_range=False,
        require_absent=False,
    )


def _check_correction(actual: Any, expected: dict[str, Any], *, label: str) -> None:
    for field in (
        "epsilon",
        "df2",
        "factor_b_df1",
        "factor_b_p_value",
        "interaction_df1",
        "interaction_p_value",
    ):
        _assert_close(getattr(actual, field), expected[field], label=f"{label}.{field}")


def test_repeated_measures_two_way_anova_golden_against_r() -> None:
    """Compare mixed repeated-measures two-way ANOVA results with base R."""
    rows = _load_input()
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    assert len(expected["cases"]) >= 11

    for case in expected["cases"]:
        params = RepeatedMeasuresTwoWayAnovaParams(**case["params"])
        result = compute_repeated_measures_two_way_anova(_build_input(case, rows), params)
        label = case["name"]
        assert result.table_id == 16
        assert result.table_name == "Repeated-measures two-way golden data"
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
        assert len(result.rows.groups) == len(want_rows["groups"])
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

        for actual_a, want_a in zip(result.factor_a_means, case["factor_a_means"], strict=True):
            _assert_close(actual_a, want_a, label=f"{label}.factor_a_mean")
        for actual_b, want_b in zip(result.factor_b_means, case["factor_b_means"], strict=True):
            _assert_close(actual_b, want_b, label=f"{label}.factor_b_mean")

        assert len(result.cell_summaries) == len(case["cell_summaries"])
        for cell, want_cell in zip(result.cell_summaries, case["cell_summaries"], strict=True):
            prefix = f"{label}.cell[{want_cell['factor_a_level']},{want_cell['factor_b_level']}]"
            for field in (
                "factor_a_index",
                "factor_a_level",
                "factor_b_index",
                "factor_b_level",
                "n",
                "missing",
                "non_numeric",
            ):
                assert getattr(cell, field) == want_cell[field], f"{prefix}.{field}"
            _assert_close(cell.mean, want_cell["mean"], label=f"{prefix}.mean")
            _assert_close(cell.sd, want_cell["sd"], label=f"{prefix}.sd")
            assert cell.notes == want_cell["notes"], f"{prefix}.notes"

        assert len(result.effects) == len(case["effects"])
        for effect, want_effect in zip(result.effects, case["effects"], strict=True):
            prefix = f"{label}.effect[{want_effect['source']}]"
            assert effect.source == want_effect["source"], f"{prefix}.source"
            assert effect.stratum == want_effect["stratum"], f"{prefix}.stratum"
            assert effect.df == want_effect["df"], f"{prefix}.df"
            for field in ("ss", "ms", "statistic", "p_value", "partial_eta_squared"):
                _assert_close(getattr(effect, field), want_effect[field], label=f"{prefix}.{field}")
            if want_effect["note"] is None:
                assert effect.note is None, f"{prefix}.note"
            else:
                assert effect.note, f"{prefix}.note"
            if want_effect["statistic"] is None and want_effect["source"].startswith(
                ("Factor", "A x")
            ):
                assert effect.note, f"{prefix}.note (unavailable)"
            if effect.p_value is not None:
                assert 0.0 <= effect.p_value <= 1.0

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
        _assert_close(
            sphericity.mauchly_w,
            want_sphericity["mauchly_w"],
            label=f"{label}.sphericity.mauchly_w",
        )
        _assert_close(
            sphericity.mauchly_p_value,
            want_sphericity["mauchly_p_value"],
            label=f"{label}.sphericity.mauchly_p_value",
        )
        _check_correction(
            sphericity.greenhouse_geisser,
            want_sphericity["greenhouse_geisser"],
            label=f"{label}.sphericity.greenhouse_geisser",
        )
        _check_correction(
            sphericity.huynh_feldt,
            want_sphericity["huynh_feldt"],
            label=f"{label}.sphericity.huynh_feldt",
        )
        if want_sphericity["note"] is None:
            assert sphericity.note is None
        else:
            assert sphericity.note

        assert result.checks, f"{label}: checklist missing"
        assert all(check.detail for check in result.checks)
        assert result.summary
