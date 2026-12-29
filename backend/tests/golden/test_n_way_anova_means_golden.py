from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from app.graphs.n_way_anova_means import compute_n_way_anova_means_graph
from app.graphs.n_way_anova_means_models import NWayAnovaMeansGraphParams
from app.stats.n_way_anova import NWayAnovaColumn, NWayAnovaInput
from app.stats.n_way_anova_means import (
    NWayAnovaMeansParams,
    compute_n_way_anova_means,
)
from tests.golden.golden_checks import assert_close, load_expected, load_rows

GOLDEN_DIR = Path(__file__).parent / "n_way_anova_means"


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
        table_name="N-way ANOVA means golden data",
        kind=case["expected_kind"],
        columns=columns,
        rows=remapped_rows,
    )


def test_n_way_anova_means_golden_against_r() -> None:
    rows = load_rows(GOLDEN_DIR)
    expected = load_expected(GOLDEN_DIR)
    assert len(expected["cases"]) >= 1

    for case in expected["cases"]:
        params = NWayAnovaMeansParams(**case["params"])
        result = compute_n_way_anova_means(_build_input(case, rows), params)
        assert result.table_id == 23
        assert result.table_name == "N-way ANOVA means golden data"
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
            (mean.margin_index, tuple(mean.level_indices)): mean for mean in result.means
        }
        expected_by_key = {
            (mean["margin_index"], tuple(mean["level_indices"])): mean for mean in case["means"]
        }
        assert actual_by_key.keys() == expected_by_key.keys()
        for key, want_mean in expected_by_key.items():
            actual_mean = actual_by_key[key]
            assert actual_mean.source == want_mean["source"]
            assert actual_mean.factor_indices == want_mean["factor_indices"]
            assert actual_mean.levels == want_mean["levels"]
            assert actual_mean.available == want_mean["available"]
            _assert_close(actual_mean.estimate, want_mean["estimate"], label="estimate")
            _assert_close(
                actual_mean.standard_error,
                want_mean["standard_error"],
                label="standard_error",
            )
            _assert_close(actual_mean.df, want_mean["df"], label="df")
            _assert_close(actual_mean.ci_lower, want_mean["ci_lower"], label="ci_lower")
            _assert_close(actual_mean.ci_upper, want_mean["ci_upper"], label="ci_upper")
            if actual_mean.available:
                assert actual_mean.note is None
            else:
                assert actual_mean.note


def test_n_way_anova_means_graph_matches_golden_emmeans_values() -> None:
    rows = load_rows(GOLDEN_DIR)
    expected = load_expected(GOLDEN_DIR)
    for case in expected["cases"]:
        first_margin = case["params"]["margins"][0]
        params = NWayAnovaMeansParams(
            response_column=case["params"]["response_column"],
            factor_columns=case["params"]["factor_columns"],
            margins=[first_margin],
            confidence_level=case["params"]["confidence_level"],
            weights=case["params"]["weights"],
        )
        analysis = compute_n_way_anova_means(_build_input(case, rows), params)
        graph = compute_n_way_anova_means_graph(
            analysis,
            NWayAnovaMeansGraphParams(analysis=params),
        )
        expected_means = [mean for mean in case["means"] if mean["margin_index"] == 0]
        expected_by_levels = {tuple(mean["levels"]): mean for mean in expected_means}
        plottable = [
            mean
            for mean in analysis.means
            if mean.available
            and mean.estimate is not None
            and mean.ci_lower is not None
            and mean.ci_upper is not None
        ]
        assert len(graph.categories) == len(plottable)
        plotted = graph.figure.data[0] if graph.figure.data else None
        if plottable:
            assert plotted is not None
        for index, (category, mean) in enumerate(zip(graph.categories, plottable, strict=True)):
            want = expected_by_levels[tuple(mean.levels)]
            assert category == " / ".join(mean.levels)
            assert mean.available == want["available"]
            _assert_close(mean.estimate, want["estimate"], label="graph estimate")
            _assert_close(mean.ci_lower, want["ci_lower"], label="graph ci_lower")
            _assert_close(mean.ci_upper, want["ci_upper"], label="graph ci_upper")
            assert plotted is not None
            assert plotted["y"][index] == mean.estimate
            assert plotted["error_y"]["array"][index] == pytest.approx(
                mean.ci_upper - mean.estimate
            )
            assert plotted["error_y"]["arrayminus"][index] == pytest.approx(
                mean.estimate - mean.ci_lower
            )
