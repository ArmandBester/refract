from __future__ import annotations

import json
import warnings
from pathlib import Path
from typing import Any

import numpy as np
import statsmodels.api as sm

from app.stats.poisson_regression import compute_poisson_regression
from app.stats.poisson_regression_models import (
    PoissonRegressionColumn,
    PoissonRegressionInput,
    PoissonRegressionParams,
)
from tests.golden.golden_checks import assert_close, load_expected, load_table

GOLDEN_DIR = Path(__file__).parent / "poisson_regression"


def _assert_close(actual: float | None, expected: float | None, *, label: str) -> None:
    assert_close(actual, expected, label=label, rtol=1e-5, atol=1e-7)


def _input(case: dict[str, Any]) -> PoissonRegressionInput:
    header, body = load_table(GOLDEN_DIR, case["input_file"])
    columns = [PoissonRegressionColumn(title=title, role="value") for title in header]
    return PoissonRegressionInput(
        table_id=97,
        table_name="Poisson golden data",
        kind="multiple_variables",
        columns=columns,
        rows=body,
    )


def _statsmodels_fit(case: dict[str, Any]) -> Any:
    design = case["design"]
    x = np.asarray(design["x"], dtype=float)
    y = np.asarray(design["y"], dtype=float)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return sm.GLM(y, x, family=sm.families.Poisson()).fit(
            disp=False, maxiter=100, tol=1e-12
        )


def test_poisson_regression_golden_against_r() -> None:
    expected = load_expected(GOLDEN_DIR)
    assert len(expected["cases"]) >= 5
    case_names = {case["name"] for case in expected["cases"]}
    assert {
        "numeric_predictors",
        "single_predictor",
        "categorical_reference_b",
    } <= case_names

    for case in expected["cases"]:
        params = PoissonRegressionParams(**case["params"])
        result = compute_poisson_regression(_input(case), params)
        label = case["name"]

        assert result.table_id == 97, label
        assert result.table_name == "Poisson golden data", label
        assert result.kind == "multiple_variables", label
        assert result.params == params, label
        assert result.available is case["available"], f"{label}: availability"
        assert result.note == case["note"], f"{label}: note"
        assert result.n_rows_used == case["n_rows_used"], f"{label}: used rows"
        assert result.n_rows_excluded == case["n_rows_excluded"], f"{label}: excluded rows"
        assert result.total_count == case["total_count"], f"{label}: total count"
        assert result.zero_count == case["zero_count"], f"{label}: zero count"
        json.dumps(result.model_dump(), allow_nan=False)

        want_outcome = case["outcome"]
        assert result.outcome is not None, f"{label}: outcome"
        assert result.outcome.column_index == want_outcome["column_index"], label
        assert result.outcome.column == want_outcome["column"], label
        assert result.outcome.min_count == want_outcome["min_count"], label
        assert result.outcome.max_count == want_outcome["max_count"], label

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
                "rate_ratio",
                "rr_ci_lower",
                "rr_ci_upper",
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
        assert "Poisson regression" in result.summary, f"{label}: summary"


def test_poisson_regression_golden_against_statsmodels() -> None:
    expected = load_expected(GOLDEN_DIR)
    for case in expected["cases"]:
        label = case["name"]
        params = PoissonRegressionParams(**case["params"])
        if not case["available"]:
            result = compute_poisson_regression(_input(case), params)
            assert result.available is False, label
            continue

        reference = _statsmodels_fit(case)
        result = compute_poisson_regression(_input(case), params)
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
        from scipy import stats

        _assert_close(
            result.overall.p_value,
            float(stats.chi2.sf(2.0 * (reference.llf - reference.llnull), int(reference.df_model))),
            label=f"{label}.llr_p",
        )
