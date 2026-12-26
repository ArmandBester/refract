from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

import pytest

from app.stats.contingency import (
    ContingencyColumn,
    ContingencyInput,
    ContingencyParams,
    compute_contingency,
)

GOLDEN_DIR = Path(__file__).parent / "contingency"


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


def _load_table(file_name: str) -> tuple[list[str], list[list[str]]]:
    with (GOLDEN_DIR / file_name).open(newline="", encoding="utf-8") as handle:
        rows = list(csv.reader(handle))
    return rows[0], rows[1:]


def _input(file_name: str) -> ContingencyInput:
    header, rows = _load_table(file_name)
    columns = [ContingencyColumn(title=header[0], role="label")]
    columns.extend(ContingencyColumn(title=title, role="value") for title in header[1:])
    return ContingencyInput(
        table_id=78,
        table_name="Contingency golden data",
        kind="contingency",
        columns=columns,
        rows=[[cell if cell != "" else None for cell in row] for row in rows],
    )


def _check_effect(actual: Any, expected: dict[str, Any], *, label: str) -> None:
    assert actual.available is expected["available"], f"{label}: availability"
    assert actual.method == "woolf_log"
    if not expected["available"]:
        assert actual.estimate is None
        assert actual.ci_lower is None
        assert actual.ci_upper is None
        assert actual.note
        return
    _assert_close(actual.estimate, expected["estimate"], label=f"{label}.estimate")
    _assert_close(actual.ci_lower, expected["ci_lower"], label=f"{label}.ci_lower")
    _assert_close(actual.ci_upper, expected["ci_upper"], label=f"{label}.ci_upper")
    assert actual.note is None


def test_contingency_golden_against_r() -> None:
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    assert len(expected["cases"]) >= 10

    for case in expected["cases"]:
        params = ContingencyParams(**case["params"])
        result = compute_contingency(_input(case["input_file"]), params)
        label = case["name"]

        assert result.table_id == 78
        assert result.table_name == "Contingency golden data"
        assert result.kind == "contingency"
        assert result.params == params
        assert result.row_labels == case["row_labels"], f"{label}: row labels"
        assert result.column_labels == case["column_labels"], f"{label}: column labels"
        assert result.counts == case["counts"], f"{label}: counts"
        json.dumps(result.model_dump(), allow_nan=False)

        want_chi = case["chi_square"]
        assert result.chi_square.available is want_chi["available"], f"{label}: chi square"
        assert result.chi_square.yates_correction is params.yates_correction
        if want_chi["available"]:
            _assert_close(
                result.chi_square.statistic,
                want_chi["statistic"],
                label=f"{label}.chi_square.statistic",
            )
            assert result.chi_square.df == want_chi["df"], f"{label}: chi square df"
            _assert_close(
                result.chi_square.p_value,
                want_chi["p_value"],
                label=f"{label}.chi_square.p_value",
            )
            assert result.chi_square.note is None
        else:
            assert result.chi_square.statistic is None
            assert result.chi_square.df is None
            assert result.chi_square.p_value is None
            assert result.chi_square.note

        want_fisher = case["fisher_exact"]
        assert result.fisher_exact.available is want_fisher["available"], f"{label}: fisher"
        if want_fisher["available"]:
            _assert_close(
                result.fisher_exact.p_value,
                want_fisher["p_value"],
                label=f"{label}.fisher_exact.p_value",
            )
            assert result.fisher_exact.note is None
        else:
            assert result.fisher_exact.p_value is None
            assert result.fisher_exact.note

        _check_effect(result.odds_ratio, case["odds_ratio"], label=f"{label}.odds_ratio")
        _check_effect(result.relative_risk, case["relative_risk"], label=f"{label}.relative_risk")

        assert result.checks, f"{label}: checks missing"
        assert all(check.detail for check in result.checks)
        assert result.summary, f"{label}: summary missing"
