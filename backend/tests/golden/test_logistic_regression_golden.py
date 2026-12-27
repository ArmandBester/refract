from __future__ import annotations

import csv
import json
import warnings
from pathlib import Path
from typing import Any

import pytest
import statsmodels.api as sm

from app.stats.logistic_regression import compute_logistic_regression
from app.stats.logistic_regression_models import (
    LogisticRegressionColumn,
    LogisticRegressionInput,
    LogisticRegressionParams,
)

GOLDEN_DIR = Path(__file__).parent / "logistic_regression"


def _assert_close(actual: float | None, expected: float | None, *, label: str) -> None:
    if expected is None:
        assert actual is None, f"{label}: expected None, got {actual!r}"
        return
    assert actual is not None, f"{label}: expected {expected!r}, got None"
    assert actual == pytest.approx(expected, rel=1e-5, abs=1e-7), (
        f"{label}: expected {expected!r}, got {actual!r}"
    )


def _input(case: dict[str, Any]) -> LogisticRegressionInput:
    with (GOLDEN_DIR / case["input_file"]).open(newline="", encoding="utf-8") as handle:
        rows = list(csv.reader(handle))
    header = rows[0]
    body: list[list[str | None]] = [
        [cell if cell != "" else None for cell in row] for row in rows[1:]
    ]
    columns = [LogisticRegressionColumn(title=title, role="value") for title in header]
    return LogisticRegressionInput(
        table_id=96,
        table_name="Logistic golden data",
        kind="multiple_variables",
        columns=columns,
        rows=body,
    )


def _statsmodels_fit(case: dict[str, Any]):
    design = case["design"]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return sm.Logit(design["y"], design["x"]).fit(
            disp=False, maxiter=100, tol=1e-12, method="newton"
        )


def test_logistic_regression_golden_against_r() -> None:
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    assert len(expected["cases"]) >= 8
    case_names = {case["name"] for case in expected["cases"]}
    assert {
        "numeric_predictors",
        "numeric_narrow_ci",
        "single_predictor",
        "outcome_not_first",
        "categorical_reference_b",
        "two_categorical_references",
        "missing_rows_excluded",
        "complete_separation",
    } <= case_names

    for case in expected["cases"]:
        params = LogisticRegressionParams(**case["params"])
        result = compute_logistic_regression(_input(case), params)
        label = case["name"]

        assert result.table_id == 96, label
        assert result.table_name == "Logistic golden data", label
        assert result.kind == "multiple_variables", label
        assert result.params == params, label
        assert result.available is case["available"], f"{label}: availability"
        assert result.note == case["note"], f"{label}: note"
        assert result.n_rows_used == case["n_rows_used"], f"{label}: used rows"
        assert result.n_rows_excluded == case["n_rows_excluded"], f"{label}: excluded rows"
        assert result.n_events == case["n_events"], f"{label}: events"
        assert result.n_non_events == case["n_non_events"], f"{label}: non-events"
        json.dumps(result.model_dump(), allow_nan=False)

        want_outcome = case["outcome"]
        assert result.outcome is not None, f"{label}: outcome"
        assert result.outcome.column_index == want_outcome["column_index"], label
        assert result.outcome.column == want_outcome["column"], label
        assert result.outcome.levels == want_outcome["levels"], label
        assert result.outcome.reference_level == want_outcome["reference_level"], label
        assert result.outcome.event_level == want_outcome["event_level"], label

        assert len(result.predictors) == len(case["predictors"]), f"{label}: predictors"
        for predictor, want_predictor in zip(result.predictors, case["predictors"], strict=True):
            assert predictor.column_index == want_predictor["column_index"], label
            assert predictor.column == want_predictor["column"], label
            assert predictor.coding == want_predictor["coding"], label
            assert predictor.levels == want_predictor["levels"], label
            assert predictor.reference_level == want_predictor["reference_level"], label

        if not case["available"]:
            assert result.coefficients == [], f"{label}: unavailable coefficients"
            assert result.log_likelihood is None, f"{label}: unavailable loglik"
            assert result.residual_degrees_of_freedom is None, f"{label}: unavailable residual df"
            assert result.overall.statistic is None, f"{label}: unavailable overall"
            assert "not available" in result.summary, f"{label}: summary"
            assert result.checks, f"{label}: checks"
            continue

        assert result.residual_degrees_of_freedom == case["residual_degrees_of_freedom"], (
            f"{label}: residual df"
        )
        assert len(result.coefficients) == len(case["coefficients"]), f"{label}: coefficients"
        for coefficient, want_coefficient in zip(
            result.coefficients, case["coefficients"], strict=True
        ):
            prefix = f"{label}.{want_coefficient['term']}"
            for field in (
                "term",
                "column_index",
                "column",
                "coding",
                "level",
                "reference_level",
            ):
                assert getattr(coefficient, field) == want_coefficient[field], f"{prefix}.{field}"
            for field in (
                "estimate",
                "standard_error",
                "z",
                "p_value",
                "ci_lower",
                "ci_upper",
                "odds_ratio",
                "or_ci_lower",
                "or_ci_upper",
            ):
                _assert_close(
                    getattr(coefficient, field),
                    want_coefficient[field],
                    label=f"{prefix}.{field}",
                )

        _assert_close(result.log_likelihood, case["log_likelihood"], label=f"{label}.llf")
        _assert_close(
            result.null_log_likelihood,
            case["null_log_likelihood"],
            label=f"{label}.null_llf",
        )
        _assert_close(result.null_deviance, case["null_deviance"], label=f"{label}.null_dev")
        _assert_close(
            result.residual_deviance,
            case["residual_deviance"],
            label=f"{label}.residual_dev",
        )
        _assert_close(result.aic, case["aic"], label=f"{label}.aic")
        _assert_close(result.mcfadden_r2, case["mcfadden_r2"], label=f"{label}.mcfadden")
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
        assert "Logistic regression" in result.summary, f"{label}: summary"


def test_logistic_regression_golden_against_statsmodels() -> None:
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    for case in expected["cases"]:
        label = case["name"]
        params = LogisticRegressionParams(**case["params"])
        if not case["available"]:
            try:
                reference = _statsmodels_fit(case)
            except Exception:
                pass
            else:
                assert not bool(reference.mle_retvals.get("converged", False)), label
            result = compute_logistic_regression(_input(case), params)
            assert result.available is False, label
            continue

        reference = _statsmodels_fit(case)
        result = compute_logistic_regression(_input(case), params)
        assert result.available is True, label
        assert len(result.coefficients) == len(reference.params), label

        for coefficient, estimate, standard_error, z_value, p_value in zip(
            result.coefficients,
            reference.params,
            reference.bse,
            reference.tvalues,
            reference.pvalues,
            strict=True,
        ):
            prefix = f"{label}.{coefficient.term}"
            _assert_close(coefficient.estimate, float(estimate), label=f"{prefix}.estimate")
            _assert_close(
                coefficient.standard_error,
                float(standard_error),
                label=f"{prefix}.se",
            )
            _assert_close(coefficient.z, float(z_value), label=f"{prefix}.z")
            _assert_close(coefficient.p_value, float(p_value), label=f"{prefix}.p")

        intervals = reference.conf_int(alpha=1.0 - params.confidence_level)
        for index, coefficient in enumerate(result.coefficients):
            _assert_close(
                coefficient.ci_lower,
                float(intervals[index][0]),
                label=f"{label}.{coefficient.term}.ci_lower",
            )
            _assert_close(
                coefficient.ci_upper,
                float(intervals[index][1]),
                label=f"{label}.{coefficient.term}.ci_upper",
            )

        _assert_close(result.log_likelihood, float(reference.llf), label=f"{label}.llf")
        _assert_close(
            result.null_log_likelihood,
            float(reference.llnull),
            label=f"{label}.null_llf",
        )
        _assert_close(result.aic, float(reference.aic), label=f"{label}.aic")
        _assert_close(
            result.overall.statistic,
            float(2.0 * (reference.llf - reference.llnull)),
            label=f"{label}.llr",
        )
        assert result.overall.df == int(reference.df_model), f"{label}: llr df"
        _assert_close(
            result.overall.p_value,
            float(reference.llr_pvalue),
            label=f"{label}.llr_p",
        )
