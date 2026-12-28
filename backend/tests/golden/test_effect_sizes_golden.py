from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from app.graphs.bracket_models import (
    DunnBracketSource,
    NemenyiBracketSource,
    TukeyHsdBracketSource,
)
from app.graphs.models import (
    ColumnGraphInput,
    ColumnGraphParams,
    GraphColumnSpec,
    GroupedGraphInput,
    GroupedGraphParams,
)
from app.stats.dunn import compute_dunn_posthoc
from app.stats.dunn_models import (
    DunnPosthocColumn,
    DunnPosthocInput,
    DunnPosthocParams,
)
from app.stats.nemenyi import compute_nemenyi
from app.stats.nemenyi_models import NemenyiColumn, NemenyiInput, NemenyiParams
from app.stats.tukey_hsd import (
    TukeyHsdColumn,
    TukeyHsdInput,
    TukeyHsdParams,
    compute_tukey_hsd,
)
from tests.golden.golden_checks import assert_close, assert_close_sequence
from tests.unit.graph_analysis_support import build_column_graph as compute_column_graph
from tests.unit.graph_analysis_support import build_grouped_graph as compute_grouped_graph

GOLDEN_DIR = Path(__file__).parent / "effect_sizes"


def _load_input() -> tuple[list[str], list[list[str | None]]]:
    with (GOLDEN_DIR / "input.csv").open(newline="", encoding="utf-8") as handle:
        rows = list(csv.reader(handle))
    titles = rows[0]
    data: list[list[str | None]] = [
        [cell if cell != "" else None for cell in row] for row in rows[1:]
    ]
    return titles, data


def _close(actual: float | None, expected: float, *, label: str) -> None:
    assert_close(actual, expected, label=label, rtol=1e-7, atol=1e-9)


def _load_expected() -> dict[str, Any]:
    expected: dict[str, Any] = json.loads(
        (GOLDEN_DIR / "expected.json").read_text(encoding="utf-8")
    )
    return expected


def test_hedges_g_matches_noncentral_t_reference() -> None:
    titles, rows = _load_input()
    expected = _load_expected()
    result = compute_tukey_hsd(
        TukeyHsdInput(
            table_id=20,
            table_name="Effect Size golden",
            kind="column",
            columns=[TukeyHsdColumn(title=title) for title in titles],
            rows=rows,
        ),
        TukeyHsdParams(),
    )
    assert len(result.comparisons) == len(expected["hedges_g"])
    for actual, want in zip(result.comparisons, expected["hedges_g"], strict=True):
        assert actual.group_a_index == want["group_a_index"]
        assert actual.group_b_index == want["group_b_index"]
        _close(actual.effect_size, want["effect_size"], label="effect_size")
        _close(actual.effect_size_ci_lower, want["effect_size_ci_lower"], label="lower")
        _close(actual.effect_size_ci_upper, want["effect_size_ci_upper"], label="upper")


def test_dunn_and_nemenyi_rank_interval_reference() -> None:
    titles, rows = _load_input()
    expected = _load_expected()
    dunn = compute_dunn_posthoc(
        DunnPosthocInput(
            table_id=20,
            table_name="Effect Size golden",
            kind="column",
            columns=[DunnPosthocColumn(title=title) for title in titles],
            rows=rows,
        ),
        DunnPosthocParams(),
    )
    for actual, want in zip(dunn.comparisons, expected["dunn"], strict=True):
        assert actual.group_a_index == want["group_a_index"]
        assert actual.group_b_index == want["group_b_index"]
        _close(actual.mean_rank_difference, want["mean_rank_difference"], label="dunn diff")
        _close(actual.ci_lower, want["ci_lower"], label="dunn lower")
        _close(actual.ci_upper, want["ci_upper"], label="dunn upper")

    nemenyi = compute_nemenyi(
        NemenyiInput(
            table_id=20,
            table_name="Effect Size golden",
            kind="grouped",
            columns=[NemenyiColumn(title=title) for title in titles],
            rows=rows,
        ),
        NemenyiParams(),
    )
    for actual_nemenyi, want_nemenyi in zip(nemenyi.comparisons, expected["nemenyi"], strict=True):
        assert actual_nemenyi.group_a_index == want_nemenyi["group_a_index"]
        assert actual_nemenyi.group_b_index == want_nemenyi["group_b_index"]
        _close(
            actual_nemenyi.mean_rank_difference,
            want_nemenyi["mean_rank_difference"],
            label="nemenyi diff",
        )
        _close(actual_nemenyi.ci_lower, want_nemenyi["ci_lower"], label="nemenyi lower")
        _close(actual_nemenyi.ci_upper, want_nemenyi["ci_upper"], label="nemenyi upper")


def test_effect_size_graph_matches_golden_hedges_g() -> None:
    titles, rows = _load_input()
    expected = _load_expected()
    result = compute_column_graph(
        ColumnGraphInput(
            table_id=20,
            table_name="Effect Size golden",
            kind="column",
            column_titles=titles,
            rows=rows,
        ),
        ColumnGraphParams(
            graph_type="effect-size",
            bracket_source=TukeyHsdBracketSource(
                params=TukeyHsdParams(alpha=0.05, confidence_level=0.95),
                only_significant=False,
            ),
        ),
    )
    trace = result.figure.data[0]
    assert_close_sequence(
        trace["x"],
        [item["effect_size"] for item in expected["hedges_g"]],
        label="hedges_g.x",
        rtol=1e-7,
        atol=1e-9,
    )
    assert_close_sequence(
        trace["error_x"]["array"],
        [item["effect_size_ci_upper"] - item["effect_size"] for item in expected["hedges_g"]],
        label="hedges_g.error_upper",
        rtol=1e-7,
        atol=1e-9,
    )
    assert_close_sequence(
        trace["error_x"]["arrayminus"],
        [item["effect_size"] - item["effect_size_ci_lower"] for item in expected["hedges_g"]],
        label="hedges_g.error_lower",
        rtol=1e-7,
        atol=1e-9,
    )


def test_rank_interval_graphs_match_golden_rank_intervals() -> None:
    titles, rows = _load_input()
    expected = _load_expected()

    dunn = compute_column_graph(
        ColumnGraphInput(
            table_id=20,
            table_name="Effect Size golden",
            kind="column",
            column_titles=titles,
            rows=rows,
        ),
        ColumnGraphParams(
            graph_type="rank-interval",
            bracket_source=DunnBracketSource(
                params=DunnPosthocParams(alpha=0.05, confidence_level=0.95),
                only_significant=False,
            ),
        ),
    )
    trace = dunn.figure.data[0]
    assert_close_sequence(
        trace["x"],
        [item["mean_rank_difference"] for item in expected["dunn"]],
        label="dunn.x",
        rtol=1e-7,
        atol=1e-9,
    )
    assert_close_sequence(
        trace["error_x"]["array"],
        [item["ci_upper"] - item["mean_rank_difference"] for item in expected["dunn"]],
        label="dunn.error_upper",
        rtol=1e-7,
        atol=1e-9,
    )
    assert_close_sequence(
        trace["error_x"]["arrayminus"],
        [item["mean_rank_difference"] - item["ci_lower"] for item in expected["dunn"]],
        label="dunn.error_lower",
        rtol=1e-7,
        atol=1e-9,
    )
    assert trace["customdata"][0][3] == "Pointwise 95% CI"
    assert dunn.figure.layout["xaxis"]["title"]["text"] == "Mean rank difference"
    assert dunn.figure.layout["yaxis"]["title"]["text"] == "Comparison"
    assert dunn.brackets == []

    nemenyi = compute_grouped_graph(
        GroupedGraphInput(
            table_id=20,
            table_name="Effect Size golden",
            kind="grouped",
            columns=[GraphColumnSpec(title=title, role="value", group=None) for title in titles],
            rows=rows,
        ),
        GroupedGraphParams(
            graph_type="rank-interval",
            bracket_source=NemenyiBracketSource(
                params=NemenyiParams(alpha=0.05, confidence_level=0.95),
                only_significant=False,
            ),
        ),
    )
    trace = nemenyi.figure.data[0]
    assert_close_sequence(
        trace["x"],
        [item["mean_rank_difference"] for item in expected["nemenyi"]],
        label="nemenyi.x",
        rtol=1e-7,
        atol=1e-9,
    )
    assert_close_sequence(
        trace["error_x"]["array"],
        [item["ci_upper"] - item["mean_rank_difference"] for item in expected["nemenyi"]],
        label="nemenyi.error_upper",
        rtol=1e-7,
        atol=1e-9,
    )
    assert_close_sequence(
        trace["error_x"]["arrayminus"],
        [item["mean_rank_difference"] - item["ci_lower"] for item in expected["nemenyi"]],
        label="nemenyi.error_lower",
        rtol=1e-7,
        atol=1e-9,
    )
    assert trace["customdata"][0][3] == "Simultaneous 95% CI"
    assert nemenyi.figure.layout["xaxis"]["title"]["text"] == "Mean rank difference"
    assert nemenyi.figure.layout["yaxis"]["title"]["text"] == "Comparison"
    assert nemenyi.brackets == []
