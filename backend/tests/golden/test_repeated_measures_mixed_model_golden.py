from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

from app.stats.repeated_measures_mixed_model import (
    RepeatedMeasuresMixedModelColumn,
    RepeatedMeasuresMixedModelInput,
    RepeatedMeasuresMixedModelParams,
    compute_repeated_measures_mixed_model,
)

GOLDEN_DIR = Path(__file__).parent / "repeated_measures_mixed_model"


def _load_input(filename: str = "input.csv") -> list[list[str | None]]:
    with (GOLDEN_DIR / filename).open(newline="", encoding="utf-8") as handle:
        rows = list(csv.reader(handle))
    return [[cell if cell != "" else None for cell in row] for row in rows[1:]]


def _assert_close(actual: float | None, expected: float | None, *, label: str) -> None:
    if expected is None:
        assert actual is None, f"{label}: expected None, got {actual!r}"
        return
    assert actual is not None, f"{label}: expected {expected!r}, got None"
    assert actual == pytest.approx(expected, rel=1e-7, abs=1e-7), (
        f"{label}: expected {expected!r}, got {actual!r}"
    )


def _build_input(
    expected_case: dict, rows: list[list[str | None]]
) -> RepeatedMeasuresMixedModelInput:
    source_indices = [int(column["source_index"]) for column in expected_case["input_columns"]]
    columns = [
        RepeatedMeasuresMixedModelColumn(
            title=str(column["title"]), role="value", group=column["group"]
        )
        for column in expected_case["input_columns"]
    ]
    remapped_rows = [[row[source_index] for source_index in source_indices] for row in rows]
    return RepeatedMeasuresMixedModelInput(
        table_id=16,
        table_name="Mixed-model golden data",
        kind=expected_case["expected_kind"],
        columns=columns,
        rows=remapped_rows,
    )


def test_repeated_measures_mixed_model_golden_against_r() -> None:
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    assert len(expected["cases"]) >= 1

    for case in expected["cases"]:
        rows = _load_input(str(case.get("input_file", "input.csv")))
        params = RepeatedMeasuresMixedModelParams(**case["params"])
        result = compute_repeated_measures_mixed_model(_build_input(case, rows), params)
        label = case["name"]
        assert result.table_id == 16
        assert result.kind == case["expected_kind"]
        assert result.params == params

        assert [
            (group.group_index, group.title, group.column_index) for group in result.groups
        ] == [
            (group["group_index"], group["title"], group["column_index"])
            for group in case["groups"]
        ], f"{label}: groups"

        want_rows = case["rows"]
        assert result.rows.total_rows == want_rows["total_rows"]
        assert result.rows.subjects == want_rows["subjects"]
        assert result.rows.conditions == want_rows["conditions"]
        assert result.rows.observations == want_rows["observations"]
        assert result.rows.missing_cells == want_rows["missing_cells"]
        assert result.rows.non_numeric_cells == want_rows["non_numeric_cells"]

        _assert_close(
            result.subject_variance, case["variance"]["subject"], label=f"{label}.subject_variance"
        )
        _assert_close(
            result.residual_variance,
            case["variance"]["residual"],
            label=f"{label}.residual_variance",
        )

        want_lrt = case["likelihood_ratio"]
        assert result.likelihood_ratio.available is True
        assert result.likelihood_ratio.df == want_lrt["df"]
        _assert_close(
            result.likelihood_ratio.statistic, want_lrt["statistic"], label=f"{label}.lrt.statistic"
        )
        _assert_close(
            result.likelihood_ratio.p_value, want_lrt["p_value"], label=f"{label}.lrt.p_value"
        )

        want_effects = case["fixed_effects"]
        assert len(result.fixed_effects) == len(want_effects), f"{label}: fixed_effects length"
        for got_effect, want_effect in zip(result.fixed_effects, want_effects, strict=True):
            assert got_effect.term == want_effect["term"], f"{label}: effect term"
            for field in ("estimate", "standard_error", "df", "statistic", "p_value"):
                _assert_close(
                    getattr(got_effect, field),
                    want_effect[field],
                    label=f"{label}.effect.{want_effect['term']}.{field}",
                )

        want_contrasts = case["contrasts"]
        assert len(result.contrasts) == len(want_contrasts), f"{label}: contrasts length"
        for got_contrast, want_contrast in zip(result.contrasts, want_contrasts, strict=True):
            assert got_contrast.group_a == want_contrast["group_a"], f"{label}: contrast group_a"
            assert got_contrast.group_b == want_contrast["group_b"], f"{label}: contrast group_b"
            for field in (
                "estimate",
                "standard_error",
                "df",
                "statistic",
                "p_value",
                "p_adjusted",
                "ci_lower",
                "ci_upper",
            ):
                _assert_close(
                    getattr(got_contrast, field),
                    want_contrast[field],
                    label=f"{label}.contrast.{want_contrast['group_a']}-{want_contrast['group_b']}.{field}",
                )
            assert got_contrast.rejected == want_contrast["rejected"], f"{label}: contrast rejected"

        want_residuals = case["residuals"]
        assert len(result.residuals) == len(want_residuals), f"{label}: residuals length"
        for got_residual, want_residual in zip(result.residuals, want_residuals, strict=True):
            assert got_residual.subject == want_residual["subject"], f"{label}: residual subject"
            assert got_residual.condition == want_residual["condition"], (
                f"{label}: residual condition"
            )
            for field in (
                "fitted",
                "residual",
                "standardized_residual",
                "conditional_residual",
            ):
                _assert_close(
                    getattr(got_residual, field),
                    want_residual[field],
                    label=(
                        f"{label}.residual.{want_residual['subject']}."
                        f"{want_residual['condition']}.{field}"
                    ),
                )

        want_influence = case["influence"]
        assert len(result.influence) == len(want_influence), f"{label}: influence length"
        for got_influence, want_influence_item in zip(
            result.influence, want_influence, strict=True
        ):
            subject_ok = got_influence.subject == want_influence_item["subject"]
            assert subject_ok, f"{label}: influence subject"
            for field in ("cook_distance", "max_abs_residual"):
                _assert_close(
                    getattr(got_influence, field),
                    want_influence_item[field],
                    label=(f"{label}.influence.{want_influence_item['subject']}.{field}"),
                )
            assert got_influence.flagged == want_influence_item["flagged"], (
                f"{label}: influence flagged"
            )

        want_effects = case.get("subject_random_effects", [])
        assert len(result.subject_random_effects) == len(want_effects), (
            f"{label}: subject_random_effects length"
        )
        for got_effect, want_effect in zip(
            result.subject_random_effects, want_effects, strict=True
        ):
            assert got_effect.subject == want_effect["subject"], (
                f"{label}: subject_random_effect subject"
            )
            _assert_close(
                got_effect.random_effect,
                want_effect["random_effect"],
                label=f"{label}.subject_random_effect.{want_effect['subject']}.random_effect",
            )

        want_normality = case["residual_normality"]
        assert result.residual_normality.available == want_normality["available"]
        _assert_close(
            result.residual_normality.statistic,
            want_normality["statistic"],
            label=f"{label}.residual_normality.statistic",
        )
        _assert_close(
            result.residual_normality.p_value,
            want_normality["p_value"],
            label=f"{label}.residual_normality.p_value",
        )

        want_homogeneity = case["residual_homogeneity"]
        assert result.residual_homogeneity.available == want_homogeneity["available"]
        _assert_close(
            result.residual_homogeneity.statistic,
            want_homogeneity["statistic"],
            label=f"{label}.residual_homogeneity.statistic",
        )
        assert result.residual_homogeneity.df == want_homogeneity["df"]
        _assert_close(
            result.residual_homogeneity.p_value,
            want_homogeneity["p_value"],
            label=f"{label}.residual_homogeneity.p_value",
        )

        want_rate_test = case["missingness_rate_test"]
        assert result.missingness_rate_test.available == want_rate_test["available"]
        _assert_close(
            result.missingness_rate_test.statistic,
            want_rate_test.get("statistic"),
            label=f"{label}.missingness_rate_test.statistic",
        )
        if want_rate_test.get("df") is not None:
            assert result.missingness_rate_test.df == want_rate_test["df"]
        _assert_close(
            result.missingness_rate_test.p_value,
            want_rate_test.get("p_value"),
            label=f"{label}.missingness_rate_test.p_value",
        )

        assert result.missingness_by_subject == case["missingness_by_subject"]
        assert result.missingness_by_condition == case["missingness_by_condition"]
        assert len(result.missingness_patterns) == len(case["missingness_patterns"])
        for got_pattern, want_pattern in zip(
            result.missingness_patterns, case["missingness_patterns"], strict=True
        ):
            assert got_pattern.missing_conditions == want_pattern["missing_conditions"]
            assert got_pattern.subjects == want_pattern["subjects"]

        assert result.checks
        assert result.summary
        import json as _json

        _json.dumps(result.model_dump(), allow_nan=False)
