from __future__ import annotations

from pathlib import Path
from typing import Any

from app.stats.n_way_anova import (
    NWayAnovaColumn,
    NWayAnovaInput,
    NWayAnovaParams,
    compute_n_way_anova,
)
from tests.golden.golden_checks import assert_close, load_expected, load_rows

GOLDEN_DIR = Path(__file__).parent / "n_way_anova"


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
        table_id=22,
        table_name="N-way ANOVA golden data",
        kind=case["expected_kind"],
        columns=columns,
        rows=remapped_rows,
    )


def test_n_way_anova_golden_against_r() -> None:
    rows = load_rows(GOLDEN_DIR)
    expected = load_expected(GOLDEN_DIR)
    assert len(expected["cases"]) >= 1

    for case in expected["cases"]:
        params = NWayAnovaParams(**case["params"])
        result = compute_n_way_anova(_build_input(case, rows), params)
        assert result.table_id == 22
        assert result.table_name == "N-way ANOVA golden data"
        assert result.kind == case["expected_kind"]
        assert result.params == params
        assert result.response_column == params.response_column
        assert result.response_title == case["response_title"]
        assert result.n_rows_used == case["n_rows_used"]
        assert result.n_rows_excluded == case["n_rows_excluded"]

        assert len(result.factors) == len(case["factors"])
        for factor, want_factor in zip(result.factors, case["factors"], strict=True):
            assert factor.column_index == want_factor["column_index"]
            assert factor.column == want_factor["column"]
            assert factor.levels == want_factor["levels"]
            for actual_mean, want_mean in zip(factor.means, want_factor["means"], strict=True):
                _assert_close(actual_mean, want_mean, label=f"{factor.column}.mean")

        assert len(result.cell_summaries) == len(case["cell_summaries"])
        for cell, want_cell in zip(result.cell_summaries, case["cell_summaries"], strict=True):
            assert cell.level_indices == want_cell["level_indices"]
            assert cell.levels == want_cell["levels"]
            assert cell.n == want_cell["n"]
            _assert_close(cell.mean, want_cell["mean"], label="cell.mean")
            _assert_close(cell.sd, want_cell["sd"], label="cell.sd")

        assert len(result.effects) == len(case["effects"])
        for effect, want_effect in zip(result.effects, case["effects"], strict=True):
            assert effect.source == want_effect["source"]
            assert effect.factor_indices == want_effect["factor_indices"]
            _assert_close(effect.ss, want_effect["ss"], label=f"{effect.source}.ss")
            _assert_close(effect.df, want_effect["df"], label=f"{effect.source}.df")
            _assert_close(effect.ms, want_effect["ms"], label=f"{effect.source}.ms")
            _assert_close(
                effect.statistic,
                want_effect["statistic"],
                label=f"{effect.source}.statistic",
            )
            _assert_close(
                effect.p_value,
                want_effect["p_value"],
                label=f"{effect.source}.p_value",
            )
            _assert_close(
                effect.partial_eta_squared,
                want_effect["partial_eta_squared"],
                label=f"{effect.source}.partial_eta_squared",
            )

        assert result.residual_normality.available == case["residual_normality"]["available"]
        _assert_close(
            result.residual_normality.statistic,
            case["residual_normality"]["statistic"],
            label="residual_normality.statistic",
        )
        _assert_close(
            result.residual_normality.p_value,
            case["residual_normality"]["p_value"],
            label="residual_normality.p_value",
        )
        assert result.homogeneity.available == case["homogeneity"]["available"]
        _assert_close(
            result.homogeneity.statistic,
            case["homogeneity"]["statistic"],
            label="homogeneity.statistic",
        )
        _assert_close(
            result.homogeneity.p_value,
            case["homogeneity"]["p_value"],
            label="homogeneity.p_value",
        )
        assert len(result.checks) == case["checks_count"]
        assert result.summary == case["summary"]
