from __future__ import annotations

import csv
import json
import math
from pathlib import Path

from app.stats.nonlinear_parameter_comparison import compute_nonlinear_parameter_comparison
from app.stats.nonlinear_parameter_comparison_models import (
    NonlinearParameterComparisonColumn,
    NonlinearParameterComparisonInput,
    NonlinearParameterComparisonParams,
)

GOLDEN_DIR = Path(__file__).resolve().parents[1] / "golden" / "nonlinear_parameter_comparison"
NOTE = (
    "This t test uses SE_difference = sqrt(SE_A^2 + SE_B^2) and "
    "df = df_A + df_B; it assumes similar residual variance and sample sizes."
)


def _load_input(name: str) -> list[list[str | None]]:
    with (GOLDEN_DIR / name).open(newline="", encoding="utf-8") as handle:
        rows = list(csv.reader(handle))
    return [[cell if cell != "" else None for cell in row] for row in rows[1:]]


def _close(actual, expected, *, label: str, rtol: float, atol: float) -> None:
    if expected is None:
        assert actual is None, f"{label}: expected None, got {actual!r}"
        return
    assert actual is not None, f"{label}: expected {expected!r}, got None"
    assert math.isclose(actual, expected, rel_tol=rtol, abs_tol=atol), (
        f"{label}: expected {expected!r}, got {actual!r}"
    )


def _parameter(fit, name: str):
    for parameter in fit.parameters:
        if parameter.name == name:
            return parameter
    raise AssertionError(f"missing parameter {name}")


def test_nonlinear_parameter_comparison_golden() -> None:
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    assert len(expected["cases"]) == 6
    for case in expected["cases"]:
        params = NonlinearParameterComparisonParams(**case["params"])
        data = NonlinearParameterComparisonInput(
            table_id=1,
            table_name="golden",
            kind="xy",
            columns=[
                NonlinearParameterComparisonColumn(title=case["x_column_title"], role="x"),
                NonlinearParameterComparisonColumn(title=case["datasets"][0]["title"], role="y"),
                NonlinearParameterComparisonColumn(title=case["datasets"][1]["title"], role="y"),
            ],
            rows=_load_input(case["input"]),
        )
        result = compute_nonlinear_parameter_comparison(data, params)
        assert result.params == params
        assert result.x_column_index == case["x_column_index"]
        assert result.x_column_title == case["x_column_title"]
        assert len(result.datasets) == 2
        for got, want in zip(result.datasets, case["datasets"], strict=True):
            assert got.column_index == want["column_index"]
            assert got.title == want["title"]
            assert got.n_pairs == want["n_pairs"]
            assert got.missing_pairs == want["missing_pairs"]
            assert got.non_numeric_pairs == want["non_numeric_pairs"]
            assert got.fit.available is True
            parameter = _parameter(got.fit, params.parameter)
            _close(
                parameter.estimate,
                want["estimate"],
                label=f"{case['id']}.{got.title}.estimate",
                rtol=1e-4,
                atol=1e-5,
            )
            _close(
                parameter.standard_error,
                want["standard_error"],
                label=f"{case['id']}.{got.title}.standard_error",
                rtol=1e-3,
                atol=2e-4,
            )
            assert got.fit.residual_degrees_of_freedom == want["df"]
        comparison = result.comparison
        want_comparison = case["comparison"]
        assert comparison.available is want_comparison["available"]
        for field in (
            "estimate_a",
            "standard_error_a",
            "df_a",
            "estimate_b",
            "standard_error_b",
            "df_b",
            "difference",
            "standard_error_difference",
            "ci_lower",
            "ci_upper",
        ):
            _close(
                getattr(comparison, field),
                want_comparison[field],
                label=f"{case['id']}.{field}",
                rtol=1e-3,
                atol=2e-4,
            )
        for field in ("t", "p_value"):
            _close(
                getattr(comparison, field),
                want_comparison[field],
                label=f"{case['id']}.{field}",
                rtol=2e-3,
                atol=5e-4,
            )
        assert comparison.df == want_comparison["df"]
        assert comparison.note == NOTE
        assert params.parameter in result.summary
