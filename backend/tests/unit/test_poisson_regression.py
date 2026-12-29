from __future__ import annotations

import json
import math

import pytest

from app.stats.poisson_regression import compute_poisson_regression
from app.stats.poisson_regression_models import (
    PoissonRegressionColumn,
    PoissonRegressionInput,
    PoissonRegressionInputError,
    PoissonRegressionParams,
    PoissonRegressionReferenceLevel,
)

ROWS: list[list[str | None]] = [
    ["1", "B", "3.4"],
    ["1", "C", "5.7"],
    ["1", "A", "6.8"],
    ["0", "C", "3.9"],
    ["0", "C", "3.6"],
    ["0", "B", "7.2"],
    ["1", "A", "5.1"],
    ["1", "A", "3.9"],
    ["1", "B", "5.5"],
    ["0", "C", "4.1"],
]

def make_input(
    rows: list[list[str | None]] | None = None,
    columns: list[PoissonRegressionColumn] | None = None,
    kind: str = "multiple_variables",
) -> PoissonRegressionInput:
    return PoissonRegressionInput(
        table_id=7,
        table_name="Patient data",
        kind=kind,
        columns=columns
        or [
            PoissonRegressionColumn(title="Outcome", role="value"),
            PoissonRegressionColumn(title="Group", role="value"),
            PoissonRegressionColumn(title="Dose", role="value"),
        ],
        rows=ROWS if rows is None else rows,
    )

def make_params(**overrides: object) -> PoissonRegressionParams:
    values: dict[str, object] = {
        "outcome_column": 0,
        "predictor_columns": [1, 2],
        "reference_levels": [
            PoissonRegressionReferenceLevel(column_index=1, level="B"),
        ],
        "confidence_level": 0.95,
        "alpha": 0.05,
    }
    values.update(overrides)
    return PoissonRegressionParams(**values)

def test_encoding_reference_levels_and_result_fields() -> None:
    result = compute_poisson_regression(make_input(), make_params())
    assert result.available is True
    assert result.note is None
    assert result.n_rows_used == 10
    assert result.n_rows_excluded == 0
    assert result.total_count == 6
    assert result.zero_count == 4
    assert result.outcome is not None
    assert result.outcome.min_count == 0
    assert result.outcome.max_count == 1
    assert [(p.column_index, p.coding, p.levels, p.reference_level) for p in result.predictors] == [
        (1, "categorical", ["A", "B", "C"], "B"),
        (2, "numeric", [], None),
    ]
    assert [c.term for c in result.coefficients] == [
        "Intercept",
        "Group: A vs B",
        "Group: C vs B",
        "Dose",
    ]
    for coefficient in result.coefficients:
        assert coefficient.standard_error > 0
        assert coefficient.rate_ratio == pytest.approx(math.exp(coefficient.estimate))
        assert coefficient.rr_ci_lower == pytest.approx(math.exp(coefficient.ci_lower))
    assert result.residual_degrees_of_freedom == 6
    json.dumps(result.model_dump(), allow_nan=False)

def test_negative_outcome_unavailable() -> None:
    rows = [row.copy() for row in ROWS]
    rows[0][0] = "-1"
    with pytest.raises(PoissonRegressionInputError, match="non-negative"):
        compute_poisson_regression(make_input(rows=rows), make_params())

def test_non_numeric_outcome_unavailable() -> None:
    rows = [row.copy() for row in ROWS]
    rows[0][0] = "x"
    with pytest.raises(PoissonRegressionInputError, match="non-negative finite"):
        compute_poisson_regression(make_input(rows=rows), make_params())

def test_missing_reference_for_categorical() -> None:
    with pytest.raises(PoissonRegressionInputError, match="needs an explicit reference level"):
        compute_poisson_regression(make_input(), make_params(reference_levels=[]))

def test_wrong_kind() -> None:
    with pytest.raises(PoissonRegressionInputError, match="Multiple variables"):
        compute_poisson_regression(make_input(kind="column"), make_params())

def test_value_columns_only() -> None:
    cols = [
        PoissonRegressionColumn(title="Outcome", role="x"),
        PoissonRegressionColumn(title="Group", role="value"),
        PoissonRegressionColumn(title="Dose", role="value"),
    ]
    with pytest.raises(PoissonRegressionInputError, match="only allow value columns"):
        compute_poisson_regression(make_input(columns=cols), make_params())

def test_outcome_index_range() -> None:
    with pytest.raises(PoissonRegressionInputError, match="outside the table"):
        compute_poisson_regression(make_input(), make_params(outcome_column=5))

def test_predictor_repeat() -> None:
    with pytest.raises(PoissonRegressionInputError, match="cannot repeat"):
        compute_poisson_regression(make_input(), make_params(predictor_columns=[1, 1]))

def test_outcome_as_predictor() -> None:
    with pytest.raises(PoissonRegressionInputError, match="cannot also be a predictor"):
        compute_poisson_regression(make_input(), make_params(predictor_columns=[0, 2]))

def test_outcome_reference_rejected() -> None:
    with pytest.raises(PoissonRegressionInputError, match="outcome column cannot have"):
        compute_poisson_regression(
            make_input(),
            make_params(reference_levels=[
                PoissonRegressionReferenceLevel(column_index=0, level="0"),
                PoissonRegressionReferenceLevel(column_index=1, level="B"),
            ]),
        )

def test_unused_reference() -> None:
    with pytest.raises(PoissonRegressionInputError, match="unused column index"):
        compute_poisson_regression(
            make_input(),
            make_params(reference_levels=[
                PoissonRegressionReferenceLevel(column_index=1, level="B"),
                PoissonRegressionReferenceLevel(column_index=9, level="X"),
            ]),
        )

def test_zero_total_unavailable() -> None:
    rows = [row.copy() for row in ROWS]
    for row in rows:
        row[0] = "0"
    result = compute_poisson_regression(make_input(rows=rows), make_params())
    assert result.available is False
    assert "positive outcome total" in (result.note or "")

def test_all_missing_unavailable() -> None:
    rows = [["", "B", "3.4"] for _ in ROWS]
    with pytest.raises(PoissonRegressionInputError, match="No rows"):
        compute_poisson_regression(make_input(rows=rows), make_params())
