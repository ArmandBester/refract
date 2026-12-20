from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

import pytest

from app.stats.descriptive import (
    AndersonDarlingResult,
    ColumnStats,
    DescriptiveInput,
    DescriptiveParams,
    GrubbsResult,
    NormalityTest,
    compute_descriptive,
)

GOLDEN_DIR = Path(__file__).parent / "descriptive"


def _load_input() -> tuple[list[str], list[list[str | None]]]:
    with (GOLDEN_DIR / "input.csv").open(newline="", encoding="utf-8") as handle:
        rows = list(csv.reader(handle))
    titles = rows[0]
    data: list[list[str | None]] = [
        [cell if cell != "" else None for cell in row] for row in rows[1:]
    ]
    return titles, data


def _assert_close(actual: float | None, expected: float | None, *, label: str) -> None:
    if expected is None:
        assert actual is None, f"{label}: expected None, got {actual!r}"
        return
    assert actual is not None, f"{label}: expected {expected!r}, got None"
    assert actual == pytest.approx(expected, rel=1e-8, abs=1e-10), (
        f"{label}: expected {expected!r}, got {actual!r}"
    )


def _check_normality(actual: NormalityTest, expected: dict[str, Any], *, label: str) -> None:
    assert actual.available is expected["available"], f"{label}: availability"
    if expected["available"]:
        _assert_close(actual.statistic, expected["statistic"], label=f"{label}.statistic")
        _assert_close(actual.p_value, expected["p_value"], label=f"{label}.p_value")
    else:
        assert actual.statistic is None
        assert actual.p_value is None
        assert actual.note, f"{label}: unavailable tests need a note"
    if actual.p_value is not None:
        assert 0.0 <= actual.p_value <= 1.0


def _check_anderson_darling(
    actual: AndersonDarlingResult, expected: dict[str, Any], *, label: str
) -> None:
    assert actual.available is expected["available"], f"{label}: availability"
    if not expected["available"]:
        assert actual.statistic is None
        assert actual.critical_values == []
        assert actual.note
        return
    _assert_close(actual.statistic, expected["statistic"], label=f"{label}.statistic")
    assert len(actual.critical_values) == len(expected["critical_values"])
    for got, want in zip(actual.critical_values, expected["critical_values"], strict=True):
        assert got.significance == pytest.approx(want["significance"], abs=1e-12)
        assert got.value == pytest.approx(want["value"], abs=1e-12)


def _check_grubbs(actual: GrubbsResult, expected: dict[str, Any], *, label: str) -> None:
    assert actual.available is expected["available"], f"{label}: availability"
    if not expected["available"]:
        assert actual.statistic is None
        assert actual.critical_value is None
        assert actual.is_outlier is None
        assert actual.row_index is None
        assert actual.note
        return
    _assert_close(actual.statistic, expected["statistic"], label=f"{label}.statistic")
    _assert_close(
        actual.critical_value, expected["critical_value"], label=f"{label}.critical_value"
    )
    _assert_close(actual.p_value, expected["p_value"], label=f"{label}.p_value")
    assert actual.is_outlier is expected["is_outlier"]
    assert actual.row_index == expected["row_index"]
    _assert_close(actual.value, expected["value"], label=f"{label}.value")
    assert actual.p_value is not None
    assert 0.0 <= actual.p_value <= 1.0


def _check_column(actual: ColumnStats, expected: dict[str, Any]) -> None:
    title = expected["column_title"]
    assert actual.title == title
    assert actual.n == expected["n"]
    assert actual.missing == expected["missing"]
    assert actual.non_numeric == expected["non_numeric"]
    for field in (
        "min",
        "q1",
        "median",
        "q3",
        "max",
        "mean",
        "sd",
        "sem",
        "ci_lower",
        "ci_upper",
        "cv_percent",
        "skewness",
        "kurtosis",
        "geometric_mean",
    ):
        _assert_close(getattr(actual, field), expected[field], label=f"{title}.{field}")

    assert len(actual.frequency) == len(expected["frequency"])
    for got_bin, want_bin in zip(actual.frequency, expected["frequency"], strict=True):
        assert got_bin.count == want_bin["count"]
        _assert_close(got_bin.lower, want_bin["lower"], label=f"{title}.frequency.lower")
        _assert_close(got_bin.upper, want_bin["upper"], label=f"{title}.frequency.upper")
    assert sum(b.count for b in actual.frequency) == actual.n

    assert len(actual.qq) == len(expected["qq"])
    for got_point, want_point in zip(actual.qq, expected["qq"], strict=True):
        _assert_close(
            got_point.theoretical, want_point["theoretical"], label=f"{title}.qq.theoretical"
        )
        _assert_close(got_point.sample, want_point["sample"], label=f"{title}.qq.sample")

    _check_normality(actual.shapiro_wilk, expected["shapiro_wilk"], label=f"{title}.shapiro")
    _check_normality(actual.d_agostino_k2, expected["d_agostino_k2"], label=f"{title}.dagostino")
    _check_anderson_darling(
        actual.anderson_darling, expected["anderson_darling"], label=f"{title}.anderson_darling"
    )
    _check_normality(actual.kolmogorov_smirnov, expected["kolmogorov_smirnov"], label=f"{title}.ks")
    _check_grubbs(actual.grubbs, expected["grubbs"], label=f"{title}.grubbs")
    assert all(isinstance(note, str) for note in actual.notes)


def test_descriptive_golden_against_r() -> None:
    """Compare every statistic against R-generated expected values."""
    titles, rows = _load_input()
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    expected_params = expected["params"]
    params = DescriptiveParams(
        confidence_level=float(expected_params["confidence_level"]),
        frequency_bins=int(expected_params["frequency_bins"]),
        alpha=float(expected_params["alpha"]),
    )
    result = compute_descriptive(
        DescriptiveInput(
            table_id=7,
            table_name="Golden data",
            kind="column",
            column_titles=titles,
            rows=rows,
        ),
        params,
    )

    assert result.table_id == 7
    assert result.table_name == "Golden data"
    assert result.kind == "column"
    assert result.params == params
    assert len(result.columns) == len(expected["columns"])
    for actual, want in zip(result.columns, expected["columns"], strict=True):
        _check_column(actual, want)

    # The Mixed column has two text cells and one NaN cell ignored as non-numeric.
    mixed = next(column for column in result.columns if column.title == "Mixed")
    assert mixed.non_numeric == 3
    assert any("non-numeric" in note for note in mixed.notes)
    # The Ties column switches KS to the asymptotic p-value.
    ties = next(column for column in result.columns if column.title == "Ties")
    assert ties.kolmogorov_smirnov.available
    assert ties.kolmogorov_smirnov.p_value == pytest.approx(0.8707623851465134, rel=1e-8)
    # Skewed has a Grubbs outlier; Normal does not.
    skewed = next(column for column in result.columns if column.title == "Skewed")
    normal = next(column for column in result.columns if column.title == "Normal")
    assert skewed.grubbs.is_outlier is True
    assert normal.grubbs.is_outlier is False
    # Every column appears in the plain-language summary.
    for title in titles:
        assert f'"{title}"' in result.summary
