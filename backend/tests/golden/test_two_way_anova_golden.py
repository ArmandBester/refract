from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

import pytest

from app.stats.two_way_anova import (
    TwoWayAnovaColumn,
    TwoWayAnovaInput,
    TwoWayAnovaParams,
    compute_two_way_anova,
)

GOLDEN_DIR = Path(__file__).parent / "two_way_anova"


def _load_input() -> list[list[str | None]]:
    with (GOLDEN_DIR / "input.csv").open(newline="", encoding="utf-8") as handle:
        rows = list(csv.reader(handle))
    return [[cell if cell != "" else None for cell in row] for row in rows[1:]]


def _assert_close(actual: float | None, expected: float | None, *, label: str) -> None:
    if expected is None:
        assert actual is None, f"{label}: expected None, got {actual!r}"
        return
    assert actual is not None, f"{label}: expected {expected!r}, got None"
    assert actual == pytest.approx(expected, rel=1e-9, abs=1e-9), (
        f"{label}: expected {expected!r}, got {actual!r}"
    )


def _build_input(case: dict[str, Any], rows: list[list[str | None]]) -> TwoWayAnovaInput:
    source_indices = [int(column["source_index"]) for column in case["input_columns"]]
    columns = [
        TwoWayAnovaColumn(
            title=str(column["title"]),
            role="value",
            group=column["group"],
        )
        for column in case["input_columns"]
    ]
    remapped_rows = [[row[source_index] for source_index in source_indices] for row in rows]
    return TwoWayAnovaInput(
        table_id=14,
        table_name="Two-way ANOVA golden data",
        kind=case["expected_kind"],
        columns=columns,
        rows=remapped_rows,
    )


def test_two_way_anova_golden_against_r() -> None:
    rows = _load_input()
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    assert len(expected["cases"]) >= 1

    for case in expected["cases"]:
        params = TwoWayAnovaParams(**case["params"])
        result = compute_two_way_anova(_build_input(case, rows), params)
        assert result.table_id == 14
        assert result.table_name == "Two-way ANOVA golden data"
        assert result.kind == case["expected_kind"]
        assert result.params == params
        assert result.factor_a_levels == case["factor_a_levels"]
        assert result.factor_b_levels == case["factor_b_levels"]
        for actual, want in zip(result.factor_a_means, case["factor_a_means"], strict=True):
            _assert_close(actual, want, label="factor_a_mean")
        for actual, want in zip(result.factor_b_means, case["factor_b_means"], strict=True):
            _assert_close(actual, want, label="factor_b_mean")

        assert len(result.cell_summaries) == len(case["cell_summaries"])
        for actual, want in zip(result.cell_summaries, case["cell_summaries"], strict=True):
            assert actual.factor_a_level == want["factor_a_level"]
            assert actual.factor_b_level == want["factor_b_level"]
            assert actual.n == want["n"]
            assert actual.missing == want["missing"]
            assert actual.non_numeric == want["non_numeric"]
            _assert_close(actual.mean, want["mean"], label="cell.mean")
            _assert_close(actual.sd, want["sd"], label="cell.sd")

        assert len(result.effects) == len(case["effects"])
        for actual, want in zip(result.effects, case["effects"], strict=True):
            assert actual.source == want["source"]
            _assert_close(actual.ss, want["ss"], label=f"{want['source']}.ss")
            _assert_close(actual.df, want["df"], label=f"{want['source']}.df")
            _assert_close(actual.ms, want["ms"], label=f"{want['source']}.ms")
            _assert_close(actual.statistic, want["statistic"], label=f"{want['source']}.statistic")
            _assert_close(actual.p_value, want["p_value"], label=f"{want['source']}.p_value")
            _assert_close(
                actual.partial_eta_squared,
                want["partial_eta_squared"],
                label=f"{want['source']}.partial_eta_squared",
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
