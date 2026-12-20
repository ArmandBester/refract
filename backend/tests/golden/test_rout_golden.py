from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

import pytest

from app.stats.rout import RoutInput, RoutParams, RoutPoint, compute_rout

GOLDEN_DIR = Path(__file__).parent / "rout"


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
    expected: Any,
    *,
    label: str,
    rel: float = 1e-4,
    abs_: float = 1e-6,
) -> None:
    if expected is None:
        assert actual is None, f"{label}: expected None, got {actual!r}"
        return
    assert actual is not None, f"{label}: expected {expected!r}, got None"
    assert actual == pytest.approx(float(expected), rel=rel, abs=abs_), (
        f"{label}: expected {expected!r}, got {actual!r}"
    )


def _check_point(actual: RoutPoint, expected: dict[str, Any], *, label: str) -> None:
    assert actual.row_index == expected["row_index"], f"{label}.row_index"
    _assert_close(actual.value, expected["value"], label=f"{label}.value", rel=1e-9, abs_=1e-12)
    _assert_close(actual.residual, expected["residual"], label=f"{label}.residual")
    assert actual.tested is expected["tested"], f"{label}.tested"
    assert actual.is_outlier is expected["is_outlier"], f"{label}.is_outlier"
    _assert_close(actual.t_ratio, expected["t_ratio"], label=f"{label}.t_ratio")
    _assert_close(actual.p_value, expected["p_value"], label=f"{label}.p_value")
    _assert_close(actual.threshold, expected["threshold"], label=f"{label}.threshold")
    if actual.tested:
        assert actual.t_ratio is not None
        assert actual.p_value is not None
        assert actual.threshold is not None
        assert 0.0 <= actual.p_value <= 1.0
    else:
        assert actual.t_ratio is None
        assert actual.p_value is None
        assert actual.threshold is None


def test_rout_golden_against_r() -> None:
    """Compare ROUT centers, flags, residuals, tests, and trimmed stats with R."""
    titles, rows = _load_input()
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    assert len(expected["cases"]) >= 2

    for case in expected["cases"]:
        q = float(case["params"]["q"])
        params = RoutParams(q=q)
        result = compute_rout(
            RoutInput(
                table_id=13,
                table_name="ROUT golden data",
                kind="column",
                column_titles=titles,
                rows=rows,
            ),
            params,
        )
        assert result.table_id == 13
        assert result.table_name == "ROUT golden data"
        assert result.kind == "column"
        assert result.params == params
        assert len(result.columns) == len(case["columns"])
        json.dumps(result.model_dump(), allow_nan=False)

        for actual, want in zip(result.columns, case["columns"], strict=True):
            label = f"q={q}.{want['title']}"
            assert actual.column_index == want["column_index"], f"{label}.column_index"
            assert actual.title == want["title"], f"{label}.title"
            assert actual.n == want["n"], f"{label}.n"
            assert actual.missing == want["missing"], f"{label}.missing"
            assert actual.non_numeric == want["non_numeric"], f"{label}.non_numeric"
            assert actual.available is want["available"], f"{label}.available"
            assert actual.q == params.q, f"{label}.q"
            assert actual.df == want["df"], f"{label}.df"
            if not want["available"]:
                assert actual.robust_center is None
                assert actual.rsdr is None
                assert actual.points == []
                assert actual.outlier_count == 0
                assert actual.trimmed_n == 0
                assert actual.trimmed_mean is None
                assert actual.trimmed_sd is None
                assert actual.trimmed_sem is None
                assert actual.note
                continue
            _assert_close(
                actual.robust_center, want["robust_center"], label=f"{label}.robust_center"
            )
            _assert_close(actual.rsdr, want["rsdr"], label=f"{label}.rsdr")
            assert len(actual.points) == len(want["points"]), f"{label}.points"
            for got_point, want_point in zip(actual.points, want["points"], strict=True):
                _check_point(got_point, want_point, label=f"{label}.point")
            assert actual.outlier_count == want["outlier_count"], f"{label}.outlier_count"
            assert actual.outlier_count == sum(point.is_outlier for point in actual.points)
            assert actual.trimmed_n == want["trimmed_n"], f"{label}.trimmed_n"
            assert actual.trimmed_n == actual.n - actual.outlier_count
            _assert_close(actual.trimmed_mean, want["trimmed_mean"], label=f"{label}.trimmed_mean")
            _assert_close(actual.trimmed_sd, want["trimmed_sd"], label=f"{label}.trimmed_sd")
            _assert_close(actual.trimmed_sem, want["trimmed_sem"], label=f"{label}.trimmed_sem")
            assert isinstance(actual.note, str) or actual.note is None
            assert all(isinstance(note, str) for note in actual.notes)

        assert "ROUT" in result.summary
        check_names = [check.name for check in result.checks]
        assert "Numeric data" in check_names
        assert "Gaussian scatter apart from outliers" in check_names


def test_rout_golden_fixture_highlights() -> None:
    titles, rows = _load_input()
    result = compute_rout(
        RoutInput(
            table_id=13,
            table_name="ROUT golden data",
            kind="column",
            column_titles=titles,
            rows=rows,
        ),
        RoutParams(q=0.01),
    )
    columns = {column.title: column for column in result.columns}
    assert columns["Clean"].outlier_count == 1
    assert columns["Clean"].points[6].is_outlier is True
    assert columns["Package"].points[7].is_outlier is True
    assert columns["Package"].trimmed_n == 7
    assert columns["TwoOutliers"].outlier_count == 2
    assert columns["NoOutlier"].outlier_count == 0
    assert columns["TiedOutliers"].outlier_count == 2
    assert columns["Constant"].available is False
    assert columns["DegenerateBulk"].available is False
    assert columns["Short"].available is True
    assert columns["Mixed"].non_numeric == 1
    assert any("non-numeric" in note for note in columns["Mixed"].notes)
    assert "Outlier" in result.summary or "outlier" in result.summary
