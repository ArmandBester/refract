from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np
import pytest

from app.stats.column_data import parse_numeric_column, power_of_two_scale
from app.stats.one_sample import OneSampleParams
from app.stats.one_sample_wilcoxon import compute_wilcoxon_test

GOLDEN_DIR = Path(__file__).parent / "one_sample_wilcoxon"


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


def _rescale(value: float | None, scale: float) -> float | None:
    return None if value is None else value * scale


def test_one_sample_wilcoxon_golden_against_r() -> None:
    """Call the Wilcoxon helper directly and compare with base R wilcox.test."""
    titles, rows = _load_input()
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    assert len(expected["cases"]) >= 4

    for case in expected["cases"]:
        params = OneSampleParams(**case["params"])
        for want in case["columns"]:
            title = want["title"]
            label = f"{case['name']}.{title}"
            column_index = titles.index(title)
            parsed = parse_numeric_column(rows, column_index)
            values = np.asarray(parsed.values, dtype=float)
            max_absolute = max([abs(value) for value in parsed.values] + [abs(params.null_value)])
            scale = power_of_two_scale(max_absolute)
            result = compute_wilcoxon_test(values / scale, params.null_value / scale, params)
            want_wilcoxon = want["wilcoxon"]
            assert result.available is want_wilcoxon["available"], f"{label}: availability"
            _assert_close(result.statistic, want_wilcoxon["statistic"], label=f"{label}.statistic")
            _assert_close(result.p_value, want["wilcoxon"]["p_value"], label=f"{label}.p_value")
            assert result.method == want["wilcoxon"]["method"], f"{label}: method"
            _assert_close(result.z, want["wilcoxon"]["z"], label=f"{label}.z")
            _assert_close(
                result.effect_size, want["wilcoxon"]["effect_size"], label=f"{label}.effect_size"
            )
            _assert_close(
                _rescale(result.pseudo_median, scale),
                want["wilcoxon"]["pseudo_median"],
                label=f"{label}.pseudo_median",
            )
            _assert_close(
                _rescale(result.ci_lower, scale),
                want["wilcoxon"]["ci_lower"],
                label=f"{label}.ci_lower",
            )
            _assert_close(
                _rescale(result.ci_upper, scale),
                want["wilcoxon"]["ci_upper"],
                label=f"{label}.ci_upper",
            )
            assert result.ci_method == want["wilcoxon"]["ci_method"], f"{label}: ci_method"
            _assert_close(
                result.achieved_confidence_level,
                want["wilcoxon"]["achieved_confidence_level"],
                label=f"{label}.achieved_confidence_level",
            )
            assert result.zeros == want["wilcoxon"]["zeros"], f"{label}: zeros"
            assert result.ties is want["wilcoxon"]["ties"], f"{label}: ties"
            assert result.n_used == want["wilcoxon"]["n_used"], f"{label}: n_used"
            assert result.p_value is not None
            assert 0.0 <= result.p_value <= 1.0
