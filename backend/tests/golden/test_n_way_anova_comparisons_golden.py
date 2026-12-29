from __future__ import annotations

from pathlib import Path
from typing import Any

from app.stats.n_way_anova import NWayAnovaColumn, NWayAnovaInput
from app.stats.n_way_anova_comparisons import (
    NWayAnovaComparisonRequest,
    NWayAnovaComparisonsParams,
    compute_n_way_anova_comparisons,
)
from tests.golden.golden_checks import assert_close, load_expected, load_rows

GOLDEN_DIR = Path(__file__).parent / "n_way_anova_comparisons"


def _assert_close(actual: float | None, expected: float | None, *, label: str) -> None:
    assert_close(actual, expected, label=label, rtol=1e-9, atol=1e-9)


def _build_input(case: dict[str, Any], rows: list[list[str | None]]) -> NWayAnovaInput:
    source_indices = [int(column["source_index"]) for column in case["input_columns"]]
    columns = [
        NWayAnovaColumn(title=str(column["title"]), role="value")
        for column in case["input_columns"]
    ]
    remapped_rows = [[row[source_index] for source_index in source_indices] for row in rows]
    return NWayAnovaInput(
        table_id=23,
        table_name="N-way ANOVA comparisons golden data",
        kind=case["expected_kind"],
        columns=columns,
        rows=remapped_rows,
    )


def _params(case: dict[str, Any]) -> NWayAnovaComparisonsParams:
    raw = dict(case["params"])
    raw["requests"] = [NWayAnovaComparisonRequest(**request) for request in raw["requests"]]
    return NWayAnovaComparisonsParams(**raw)


def _comparison_key(comparison: dict[str, Any]) -> tuple[Any, ...]:
    return (
        comparison["request_index"],
        tuple(comparison["by_level_indices"]),
        tuple(comparison["margin_level_indices_a"]),
        tuple(comparison["margin_level_indices_b"]),
    )


def test_n_way_anova_comparisons_golden_against_r() -> None:
    rows = load_rows(GOLDEN_DIR)
    expected = load_expected(GOLDEN_DIR)
    assert len(expected["cases"]) >= 1

    for case in expected["cases"]:
        params = _params(case)
        result = compute_n_way_anova_comparisons(_build_input(case, rows), params)
        assert result.table_id == 23
        assert result.table_name == "N-way ANOVA comparisons golden data"
        assert result.kind == case["expected_kind"]
        assert result.params == params
        assert result.response_column == params.response_column
        assert result.response_title == case["response_title"]
        assert result.n_rows_used == case["n_rows_used"]
        assert result.n_rows_excluded == case["n_rows_excluded"]
        _assert_close(result.residual_df, case["residual_df"], label="residual_df")
        _assert_close(result.residual_ms, case["residual_ms"], label="residual_ms")

        assert len(result.factors) == len(case["factors"])
        for factor, want_factor in zip(result.factors, case["factors"], strict=True):
            assert factor.column_index == want_factor["column_index"]
            assert factor.column == want_factor["column"]
            assert factor.levels == want_factor["levels"]

        actual_by_key = {
            (
                comparison.request_index,
                tuple(comparison.by_level_indices),
                tuple(comparison.margin_level_indices_a),
                tuple(comparison.margin_level_indices_b),
            ): comparison
            for comparison in result.comparisons
        }
        expected_by_key = {
            _comparison_key(comparison): comparison for comparison in case["comparisons"]
        }
        assert actual_by_key.keys() == expected_by_key.keys()
        for key, want_comparison in expected_by_key.items():
            actual_comparison = actual_by_key[key]
            assert actual_comparison.source == want_comparison["source"]
            assert actual_comparison.by_source == want_comparison["by_source"]
            assert actual_comparison.margin == want_comparison["margin"]
            assert actual_comparison.by == want_comparison["by"]
            assert actual_comparison.margin_levels_a == want_comparison["margin_levels_a"]
            assert actual_comparison.margin_levels_b == want_comparison["margin_levels_b"]
            assert actual_comparison.by_levels == want_comparison["by_levels"]
            assert actual_comparison.available == want_comparison["available"]
            _assert_close(
                actual_comparison.estimate,
                want_comparison["estimate"],
                label="estimate",
            )
            _assert_close(
                actual_comparison.standard_error,
                want_comparison["standard_error"],
                label="standard_error",
            )
            _assert_close(actual_comparison.df, want_comparison["df"], label="df")
            _assert_close(
                actual_comparison.t_statistic,
                want_comparison["t_statistic"],
                label="t_statistic",
            )
            _assert_close(
                actual_comparison.p_value,
                want_comparison["p_value"],
                label="p_value",
            )
            _assert_close(
                actual_comparison.p_value_adjusted,
                want_comparison["p_value_adjusted"],
                label="p_value_adjusted",
            )
            _assert_close(
                actual_comparison.ci_lower,
                want_comparison["ci_lower"],
                label="ci_lower",
            )
            _assert_close(
                actual_comparison.ci_upper,
                want_comparison["ci_upper"],
                label="ci_upper",
            )
            if actual_comparison.available:
                assert actual_comparison.note is None
            else:
                assert actual_comparison.note
