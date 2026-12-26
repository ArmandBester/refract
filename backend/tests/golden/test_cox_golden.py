from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

import pytest

from app.stats.cox import CoxColumn, CoxInput, CoxParams, compute_cox

GOLDEN_DIR = Path(__file__).parent / "cox"


def _assert_close(actual: float | None, expected: float | None, *, label: str) -> None:
    if expected is None:
        assert actual is None, f"{label}: expected None, got {actual!r}"
        return
    assert actual is not None, f"{label}: expected {expected!r}, got None"
    assert actual == pytest.approx(expected, rel=1e-7, abs=1e-9), (
        f"{label}: expected {expected!r}, got {actual!r}"
    )


def _input(case: dict[str, Any]) -> CoxInput:
    with (GOLDEN_DIR / case["input_file"]).open(newline="", encoding="utf-8") as handle:
        rows = list(csv.reader(handle))
    header = rows[0]
    body: list[list[str | None]] = []
    for row in rows[1:]:
        body.append([cell if cell != "" else None for cell in row])
    columns = [
        CoxColumn(title=title, role=case["roles"][index]) for index, title in enumerate(header)
    ]
    return CoxInput(
        table_id=95,
        table_name="Cox golden data",
        kind="survival",
        columns=columns,
        rows=body,
    )


def test_cox_golden_against_r() -> None:
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    assert len(expected["cases"]) >= 11

    for case in expected["cases"]:
        params = CoxParams(**case["params"])
        result = compute_cox(_input(case), params)
        label = case["name"]

        assert result.table_id == 95, label
        assert result.table_name == "Cox golden data", label
        assert result.kind == "survival", label
        assert result.params == params, label
        assert result.available is case["available"], f"{label}: availability"
        assert result.note == case["note"], f"{label}: note"
        assert result.n_subjects == case["n_subjects"], f"{label}: subjects"
        assert result.n_events == case["n_events"], f"{label}: events"
        assert result.n_excluded == case["n_excluded"], f"{label}: excluded"
        json.dumps(result.model_dump(), allow_nan=False)

        assert len(result.predictors) == len(case["predictors"]), f"{label}: predictors"
        for predictor, want_predictor in zip(result.predictors, case["predictors"], strict=True):
            assert predictor.column == want_predictor["column"], f"{label}: predictor column"
            assert predictor.role == want_predictor["role"], f"{label}: predictor role"
            assert predictor.coding == want_predictor["coding"], f"{label}: predictor coding"
            assert predictor.levels == want_predictor["levels"], f"{label}: predictor levels"
            assert predictor.reference_level == want_predictor["reference_level"], (
                f"{label}: predictor reference"
            )

        want_ph = case["ph_test"]
        ph_test = result.ph_test
        assert ph_test.available is want_ph["available"], f"{label}: ph availability"
        assert ph_test.note == want_ph["note"], f"{label}: ph note"
        if want_ph["available"]:
            assert len(ph_test.terms) == len(want_ph["terms"]), f"{label}: ph terms"
            for term, want_term in zip(ph_test.terms, want_ph["terms"], strict=True):
                assert term.term == want_term["term"], f"{label}: ph term name"
                assert term.df == want_term["df"], f"{label}: ph term df"
                _assert_close(
                    term.statistic,
                    want_term["statistic"],
                    label=f"{label}.{term.term}.ph_stat",
                )
                _assert_close(
                    term.p_value,
                    want_term["p_value"],
                    label=f"{label}.{term.term}.ph_p",
                )
            _assert_close(
                ph_test.global_statistic,
                want_ph["global_statistic"],
                label=f"{label}.ph_global_stat",
            )
            assert ph_test.global_df == want_ph["global_df"], f"{label}: ph global df"
            _assert_close(
                ph_test.global_p_value,
                want_ph["global_p_value"],
                label=f"{label}.ph_global_p",
            )

        if not case["available"]:
            assert result.coefficients == [], f"{label}: unavailable coefficients"
            assert result.log_likelihood is None, f"{label}: unavailable loglik"
            assert result.overall.statistic is None, f"{label}: unavailable overall"
            assert "not available" in result.summary, f"{label}: summary"
            assert result.checks, f"{label}: checks"
            continue

        assert len(result.coefficients) == len(case["coefficients"]), f"{label}: coefficients"
        for coefficient, want_coefficient in zip(
            result.coefficients, case["coefficients"], strict=True
        ):
            prefix = f"{label}.{want_coefficient['term']}"
            assert coefficient.term == want_coefficient["term"], f"{label}: term"
            assert coefficient.column == want_coefficient["column"], f"{label}: column"
            assert coefficient.role == want_coefficient["role"], f"{label}: role"
            assert coefficient.level == want_coefficient["level"], f"{label}: level"
            assert coefficient.reference_level == want_coefficient["reference_level"], (
                f"{label}: reference level"
            )
            for field in (
                "coefficient",
                "standard_error",
                "z",
                "p_value",
                "hazard_ratio",
                "ci_lower",
                "ci_upper",
            ):
                _assert_close(
                    getattr(coefficient, field),
                    want_coefficient[field],
                    label=f"{prefix}.{field}",
                )

        _assert_close(result.log_likelihood, case["log_likelihood"], label=f"{label}.loglik")
        _assert_close(
            result.null_log_likelihood,
            case["null_log_likelihood"],
            label=f"{label}.null_loglik",
        )
        _assert_close(result.aic, case["aic"], label=f"{label}.aic")
        want_overall = case["overall"]
        _assert_close(
            result.overall.statistic,
            want_overall["statistic"],
            label=f"{label}.overall.stat",
        )
        assert result.overall.df == want_overall["df"], f"{label}: overall df"
        _assert_close(
            result.overall.p_value,
            want_overall["p_value"],
            label=f"{label}.overall.p",
        )
        assert result.checks, f"{label}: checks"
        assert all(check.detail for check in result.checks), f"{label}: check detail"
        assert "Cox" in result.summary, f"{label}: summary"
        assert "proportional-hazards" in result.summary, f"{label}: ph summary"
