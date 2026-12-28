from __future__ import annotations

import csv
import json
from pathlib import Path

from app.graphs.bracket_models import TukeyHsdBracketSource
from app.graphs.models import ColumnGraphInput, ColumnGraphParams
from app.stats.tukey_hsd_models import TukeyHsdParams
from tests.golden.golden_checks import assert_close
from tests.unit.graph_analysis_support import build_column_graph as compute_column_graph

GOLDEN_DIR = Path(__file__).parent / "brackets"


def _load_input() -> tuple[list[str], list[list[str | None]]]:
    with (GOLDEN_DIR / "input.csv").open(newline="", encoding="utf-8") as handle:
        rows = list(csv.reader(handle))
    titles = rows[0]
    data: list[list[str | None]] = [
        [cell if cell != "" else None for cell in row] for row in rows[1:]
    ]
    return titles, data


def test_bracket_stars_match_r_tukey_reference() -> None:
    titles, rows = _load_input()
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    assert len(expected["cases"]) >= 3

    for case in expected["cases"]:
        params = ColumnGraphParams(
            graph_type="bar",
            bracket_source=TukeyHsdBracketSource(
                params=TukeyHsdParams(alpha=case["alpha"], confidence_level=0.95),
                only_significant=case["only_significant"],
            ),
        )
        result = compute_column_graph(
            ColumnGraphInput(
                table_id=19,
                table_name="Bracket golden data",
                kind="column",
                column_titles=titles,
                rows=rows,
            ),
            params,
        )
        label = case["name"]
        assert result.params.bracket_source is not None
        assert result.params.bracket_source.analysis == "tukey-hsd"
        assert len(result.brackets) == len(case["expected_brackets"]), label
        for actual, want in zip(result.brackets, case["expected_brackets"], strict=True):
            assert actual.group_a_index == want["group_a_index"], label
            assert actual.group_b_index == want["group_b_index"], label
            assert actual.label == want["label"], label
            assert_close(
                actual.p_value,
                want["p_value"],
                label=label,
                rtol=1e-7,
                atol=1e-9,
            )
        annotation_texts = [
            annotation["text"] for annotation in result.figure.layout.get("annotations", [])
        ]
        assert annotation_texts == [bracket.label for bracket in result.brackets], label
        json.dumps(result.model_dump(), allow_nan=False)
