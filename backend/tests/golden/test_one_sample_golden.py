from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

import pytest

from app.stats.common import NormalityTest
from app.stats.one_sample import (
    OneSampleInput,
    OneSampleParams,
    TTestResult,
    WilcoxonResult,
    compute_one_sample,
)

GOLDEN_DIR = Path(__file__).parent / "one_sample"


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


def _assert_optional_float_or_none(actual: float | None, expected: Any, *, label: str) -> None:
    if expected is None:
        assert actual is None, f"{label}: expected None, got {actual!r}"
    else:
        assert actual == pytest.approx(float(expected), rel=1e-7, abs=1e-9), (
            f"{label}: expected {expected!r}, got {actual!r}"
        )


def _check_normality(actual: NormalityTest, expected: dict[str, Any], *, label: str) -> None:
    assert actual.available is expected["available"], f"{label}: availability"
    if expected["available"]:
        _assert_close(actual.statistic, expected["statistic"], label=f"{label}.statistic")
        _assert_close(actual.p_value, expected["p_value"], label=f"{label}.p_value")
        assert actual.p_value is not None
        assert 0.0 <= actual.p_value <= 1.0
    else:
        assert actual.statistic is None
        assert actual.p_value is None
        assert actual.note


def _check_t_test(
    actual: TTestResult | None, expected: dict[str, Any] | None, *, label: str
) -> None:
    if expected is None:
        assert actual is None, f"{label}: expected no t-test result"
        return
    assert actual is not None, f"{label}: missing t-test result"
    assert actual.available is expected["available"], f"{label}: availability"
    if not expected["available"]:
        assert actual.statistic is None
        assert actual.p_value is None
        assert actual.note
        return
    _assert_close(actual.statistic, expected["statistic"], label=f"{label}.statistic")
    assert actual.df == expected["df"]
    _assert_close(actual.p_value, expected["p_value"], label=f"{label}.p_value")
    _assert_close(
        actual.mean_difference, expected["mean_difference"], label=f"{label}.mean_difference"
    )
    _assert_optional_float_or_none(actual.ci_lower, expected["ci_lower"], label=f"{label}.ci_lower")
    _assert_optional_float_or_none(actual.ci_upper, expected["ci_upper"], label=f"{label}.ci_upper")
    _assert_close(actual.effect_size, expected["effect_size"], label=f"{label}.effect_size")
    assert actual.p_value is not None
    assert 0.0 <= actual.p_value <= 1.0


def _check_wilcoxon(
    actual: WilcoxonResult | None, expected: dict[str, Any] | None, *, label: str
) -> None:
    if expected is None:
        assert actual is None, f"{label}: expected no Wilcoxon result"
        return
    assert actual is not None, f"{label}: missing Wilcoxon result"
    assert actual.available is expected["available"], f"{label}: availability"
    if not expected["available"]:
        assert actual.p_value is None
        assert actual.note
        return
    _assert_close(actual.statistic, expected["statistic"], label=f"{label}.statistic")
    _assert_close(actual.p_value, expected["p_value"], label=f"{label}.p_value")
    assert actual.method == expected["method"]
    _assert_optional_float_or_none(actual.z, expected["z"], label=f"{label}.z")
    _assert_optional_float_or_none(
        actual.effect_size, expected["effect_size"], label=f"{label}.effect_size"
    )
    _assert_optional_float_or_none(
        actual.pseudo_median, expected["pseudo_median"], label=f"{label}.pseudo_median"
    )
    _assert_optional_float_or_none(actual.ci_lower, expected["ci_lower"], label=f"{label}.ci_lower")
    _assert_optional_float_or_none(actual.ci_upper, expected["ci_upper"], label=f"{label}.ci_upper")
    assert actual.ci_method == expected["ci_method"]
    _assert_optional_float_or_none(
        actual.achieved_confidence_level,
        expected["achieved_confidence_level"],
        label=f"{label}.achieved_confidence_level",
    )
    assert actual.zeros == expected["zeros"]
    assert actual.ties is expected["ties"]
    assert actual.n_used == expected["n_used"]
    assert actual.p_value is not None
    assert 0.0 <= actual.p_value <= 1.0


def test_one_sample_golden_against_r() -> None:
    """Compare every t/Wilcoxon result against R-generated expected values."""
    titles, rows = _load_input()
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    assert len(expected["cases"]) >= 5

    for case in expected["cases"]:
        params = OneSampleParams(**case["params"])
        result = compute_one_sample(
            OneSampleInput(
                table_id=11,
                table_name="One-sample golden data",
                kind="column",
                column_titles=titles,
                rows=rows,
            ),
            params,
        )
        assert result.table_id == 11
        assert result.table_name == "One-sample golden data"
        assert result.kind == "column"
        assert result.params == params
        json.dumps(result.model_dump(), allow_nan=False)
        columns_by_title = {column.title: column for column in result.columns}

        for want in case["columns"]:
            title = want["title"]
            label = f"{case['name']}.{title}"
            actual = columns_by_title[title]
            assert actual.n == want["n"], f"{label}: n"
            assert actual.missing == want["missing"], f"{label}: missing"
            assert actual.non_numeric == want["non_numeric"], f"{label}: non_numeric"
            _assert_close(actual.mean, want["mean"], label=f"{label}.mean")
            _assert_close(actual.sd, want["sd"], label=f"{label}.sd")
            _assert_close(actual.median, want["median"], label=f"{label}.median")
            _check_normality(actual.normality, want["normality"], label=f"{label}.normality")
            _check_t_test(actual.t_test, want["t_test"], label=f"{label}.t_test")
            _check_wilcoxon(actual.wilcoxon, want["wilcoxon"], label=f"{label}.wilcoxon")
            assert all(isinstance(note, str) for note in actual.notes)

        assert "One-sample" in result.summary or "Wilcoxon" in result.summary
        assert any(check.name == "Numeric data" for check in result.checks)
