from __future__ import annotations

import json
import math

import numpy as np
import pytest

from app.stats.pca import compute_pca
from app.stats.pca_models import PcaColumn, PcaInput, PcaInputError, PcaParams

ROWS: list[list[str | None]] = [
    ["1.2", "2.1", "5.0"],
    ["2.4", "3.9", "4.1"],
    ["3.1", "4.8", "3.9"],
    ["4.5", "5.9", "2.8"],
    ["2.8", "3.2", "4.6"],
    ["5.2", "6.1", "2.1"],
    ["3.9", "3.5", "4.0"],
    ["4.8", "6.4", "2.6"],
]


def make_input(
    rows: list[list[str | None]] | None = None,
    columns: list[PcaColumn] | None = None,
    kind: str = "multiple_variables",
) -> PcaInput:
    return PcaInput(
        table_id=7,
        table_name="Measurements",
        kind=kind,
        columns=columns
        or [
            PcaColumn(title="A", role="value"),
            PcaColumn(title="B", role="value"),
            PcaColumn(title="C", role="value"),
        ],
        rows=ROWS if rows is None else rows,
    )


def make_params(**overrides: object) -> PcaParams:
    values: dict[str, object] = {
        "column_indices": [0, 1, 2],
        "components": 2,
        "parallel_analysis": False,
        "parallel_replicates": 30,
        "parallel_percentile": 95.0,
        "seed": 0,
    }
    values.update(overrides)
    return PcaParams(**values)


def test_correlation_pca_fields_sign_rule_and_invariants() -> None:
    result = compute_pca(make_input(), make_params())
    assert result.available is True
    assert result.note is None
    assert result.n_rows_used == 8
    assert result.n_rows_excluded == 0
    assert result.column_indices == [0, 1, 2]
    assert result.column_titles == ["A", "B", "C"]
    assert result.available_components == 3
    assert result.reported_components == 2
    eigenvalues = np.asarray([entry.eigenvalue for entry in result.eigenvalues])
    assert np.all(np.diff(eigenvalues) <= 1e-12)
    assert eigenvalues.sum() == pytest.approx(3.0, rel=1e-9)
    assert sum(entry.proportion_of_variance for entry in result.eigenvalues) == pytest.approx(
        1.0, rel=1e-9
    )
    assert result.eigenvalues[-1].cumulative_proportion == pytest.approx(1.0, rel=1e-9)
    assert result.kaiser.threshold == 1.0
    assert result.kaiser.retained_components == int(np.sum(eigenvalues > 1.0))
    for entry in result.eigenvalues:
        assert entry.parallel_retained is None
    assert result.parallel_analysis.available is False
    assert result.parallel_analysis.thresholds == []
    assert result.parallel_analysis.retained_components is None
    assert result.parallel_analysis.note == "Parallel analysis is off."

    variables = {variable.column: variable for variable in result.variables}
    for index, title in enumerate(["A", "B", "C"]):
        values = np.asarray([float(row[index]) for row in ROWS])
        assert variables[title].mean == pytest.approx(float(np.mean(values)))
        assert variables[title].standard_deviation == pytest.approx(float(np.std(values, ddof=1)))

    for component in result.loadings:
        values = np.asarray([item.loading for item in component.loadings])
        assert np.linalg.norm(values) == pytest.approx(1.0, rel=1e-9)
        largest_index = int(np.argmax(np.abs(values)))
        assert values[largest_index] > 0
        assert [item.column for item in component.loadings] == ["A", "B", "C"]

    for component_index, eigenvalue in enumerate(eigenvalues[:2]):
        scores = np.asarray([score.scores[component_index] for score in result.scores])
        assert float(np.var(scores, ddof=1)) == pytest.approx(
            float(eigenvalue), rel=1e-9, abs=1e-12
        )

    checks = {check.name: check for check in result.checks}
    assert checks["Complete observations"].status == "passed"
    assert checks["Nonzero variance"].status == "passed"
    assert checks["Sample size"].status == "passed"
    assert checks["Correlation rank"].status == "passed"
    assert "Principal component analysis" in result.summary
    assert "Kaiser" in result.summary
    assert "parallel analysis is off" in result.summary.lower()
    assert result.scree_plot is None
    assert result.loadings_plot is None
    assert result.biplot is None
    json.dumps(result.model_dump(), allow_nan=False)


def test_listwise_missing_and_nonnumeric_rows() -> None:
    rows = [list(row) for row in ROWS]
    rows[1][1] = None
    rows[2][2] = ""
    rows[4][0] = "not a number"
    result = compute_pca(make_input(rows), make_params())
    assert result.available is True
    assert result.n_rows_used == 5
    assert result.n_rows_excluded == 3
    assert [score.row_index for score in result.scores] == [0, 3, 5, 6, 7]

    used_rows = [ROWS[index] for index in (0, 3, 5, 6, 7)]
    expected_mean = float(np.mean([float(row[1]) for row in used_rows if row[1] is not None]))
    assert result.variables[1].mean == pytest.approx(expected_mean)
    checks = {check.name: check for check in result.checks}
    assert checks["Complete observations"].status == "warning"
    assert "3 row(s)" in checks["Complete observations"].detail
    assert "3 row(s) were excluded" in result.summary
    json.dumps(result.model_dump(), allow_nan=False)


def test_constant_column_and_too_few_rows_return_unavailable_results() -> None:
    constant_rows = [[str(index), "5", str(index + 1)] for index in range(6)]
    constant = compute_pca(make_input(constant_rows), make_params())
    assert constant.available is False
    assert constant.note is not None and "zero variance" in constant.note
    assert constant.eigenvalues == []
    assert constant.loadings == []
    assert constant.scores == []
    assert constant.available_components == 0
    assert constant.reported_components == 0
    assert constant.kaiser.retained_components == 0
    checks = {check.name: check for check in constant.checks}
    assert checks["Nonzero variance"].status == "failed"
    assert constant.parallel_analysis.note == "Parallel analysis is off."
    assert "not available" in constant.summary
    json.dumps(constant.model_dump(), allow_nan=False)

    constant_parallel = compute_pca(
        make_input(constant_rows), make_params(parallel_analysis=True, parallel_replicates=10)
    )
    assert constant_parallel.available is False
    assert constant_parallel.parallel_analysis.available is False
    assert constant_parallel.parallel_analysis.retained_components is None
    assert constant_parallel.parallel_analysis.note == (
        "PCA is not available, so parallel analysis was not run."
    )

    few_rows = [["1", "2", "3"], [None, "4", "5"]]
    too_few = compute_pca(make_input(few_rows), make_params())
    assert too_few.available is False
    assert too_few.n_rows_used == 1
    assert too_few.note is not None and "At least 2 complete rows" in too_few.note
    checks = {check.name: check for check in too_few.checks}
    assert checks["Complete observations"].status == "failed"
    assert checks["Sample size"].status == "failed"
    assert "not available" in too_few.summary
    json.dumps(too_few.model_dump(), allow_nan=False)


def test_rank_deficient_data_reports_only_positive_components() -> None:
    rows = [
        ["1", "2", "3", "4"],
        ["2", "4", "1", "3"],
        ["5", "1", "4", "2"],
    ]
    columns = [PcaColumn(title=f"V{index + 1}", role="value") for index in range(4)]
    result = compute_pca(
        make_input(rows, columns),
        make_params(column_indices=[0, 1, 2, 3], components=4),
    )
    assert result.available is True
    assert result.available_components == 2
    assert result.reported_components == 2
    assert len(result.eigenvalues) == 2
    assert [component.component for component in result.loadings] == [1, 2]
    assert all(len(score.scores) == 2 for score in result.scores)
    checks = {check.name: check for check in result.checks}
    assert checks["Correlation rank"].status == "warning"
    assert "linearly dependent" in checks["Correlation rank"].detail

    collinear_rows = [[str(index), str(index * 2), str(-index)] for index in range(1, 6)]
    collinear_columns = [
        PcaColumn(title="A", role="value"),
        PcaColumn(title="B", role="value"),
        PcaColumn(title="C", role="value"),
    ]
    collinear = compute_pca(
        make_input(collinear_rows, collinear_columns),
        make_params(column_indices=[0, 1, 2], components=3),
    )
    assert collinear.available is True
    assert collinear.available_components == 1
    assert collinear.reported_components == 1
    assert len(collinear.eigenvalues) == 1
    assert len(collinear.loadings) == 1
    assert collinear.biplot is None


def test_parallel_analysis_is_seeded_and_flags_components() -> None:
    params = make_params(
        parallel_analysis=True,
        parallel_replicates=40,
        parallel_percentile=95.0,
        seed=11,
    )
    first = compute_pca(make_input(), params)
    second = compute_pca(make_input(), params)
    assert first.parallel_analysis.available is True
    assert first.parallel_analysis.replicates == 40
    assert first.parallel_analysis.percentile == 95.0
    assert first.parallel_analysis.seed == 11
    assert len(first.parallel_analysis.thresholds) == len(first.eigenvalues)
    assert first.parallel_analysis.thresholds == second.parallel_analysis.thresholds
    assert first.model_dump() == second.model_dump()
    for eigenvalue, threshold in zip(
        first.eigenvalues, first.parallel_analysis.thresholds, strict=True
    ):
        assert eigenvalue.parallel_retained is (eigenvalue.eigenvalue > threshold)
    assert first.parallel_analysis.retained_components == sum(
        entry.parallel_retained is True for entry in first.eigenvalues
    )

    other = compute_pca(make_input(), make_params(**{**params.model_dump(), "seed": 12}))
    assert other.parallel_analysis.thresholds != first.parallel_analysis.thresholds
    json.dumps(first.model_dump(), allow_nan=False)


def test_parallel_analysis_work_limit() -> None:
    rows = [
        [str(row + column * 0.05 + (row * column) % 3 * 0.01) for column in range(10)]
        for row in range(1000)
    ]
    columns = [PcaColumn(title=f"V{index + 1}", role="value") for index in range(10)]
    params = make_params(
        column_indices=list(range(10)),
        components=2,
        parallel_analysis=True,
        parallel_replicates=10000,
    )
    with pytest.raises(PcaInputError, match="Parallel analysis is too large"):
        compute_pca(make_input(rows, columns), params)

    constant_rows = [["5", *row[1:]] for row in rows]
    constant = compute_pca(make_input(constant_rows, columns), params)
    assert constant.available is False
    assert constant.note is not None and "zero variance" in constant.note


def test_rejects_invalid_selection_and_options() -> None:
    with pytest.raises(PcaInputError, match="Multiple variables"):
        compute_pca(make_input(kind="column"), make_params())
    bad_role = make_input()
    bad_role.columns[1] = PcaColumn(title="B", role="label")
    with pytest.raises(PcaInputError, match="only allow value columns"):
        compute_pca(bad_role, make_params())
    with pytest.raises(PcaInputError, match="outside the table"):
        compute_pca(make_input(), make_params(column_indices=[0, 1, 5]))
    with pytest.raises(PcaInputError, match="cannot repeat"):
        compute_pca(make_input(), make_params(column_indices=[0, 1, 1]))
    with pytest.raises(PcaInputError, match="cannot be more than"):
        compute_pca(
            make_input(),
            make_params(column_indices=[0, 1], components=3),
        )
    no_complete = [["bad", "2", "3"], ["4", "bad", "5"]]
    with pytest.raises(PcaInputError, match="No rows have complete numeric values"):
        compute_pca(make_input(no_complete), make_params())


def test_correlation_pca_is_invariant_to_positive_column_scaling_and_row_order() -> None:
    base = compute_pca(make_input(), make_params())
    scales = [0.5, 10.0, 3.0]
    offsets = [100.0, -4.0, 0.2]
    transformed_rows = [
        [
            f"{float(row[index]) * scales[index] + offsets[index]:.17g}"
            if row[index] is not None
            else None
            for index in range(3)
        ]
        for row in ROWS
    ]
    transformed = compute_pca(make_input(transformed_rows), make_params())
    assert transformed.available is True
    for base_entry, changed_entry in zip(base.eigenvalues, transformed.eigenvalues, strict=True):
        assert changed_entry.eigenvalue == pytest.approx(base_entry.eigenvalue, rel=1e-9)
        assert changed_entry.proportion_of_variance == pytest.approx(
            base_entry.proportion_of_variance, rel=1e-9
        )
    for base_component, changed_component in zip(base.loadings, transformed.loadings, strict=True):
        for base_loading, changed_loading in zip(
            base_component.loadings, changed_component.loadings, strict=True
        ):
            assert changed_loading.loading == pytest.approx(base_loading.loading, rel=1e-9)
    for base_score, changed_score in zip(base.scores, transformed.scores, strict=True):
        assert changed_score.scores == pytest.approx(base_score.scores, rel=1e-9, abs=1e-12)

    reversed_rows = list(reversed(ROWS))
    reversed_result = compute_pca(make_input(reversed_rows), make_params())
    assert [entry.eigenvalue for entry in reversed_result.eigenvalues] == pytest.approx(
        [entry.eigenvalue for entry in base.eigenvalues], rel=1e-9
    )
    original_by_row = {score.row_index: score.scores for score in base.scores}
    for score in reversed_result.scores:
        source_row = 7 - score.row_index
        assert score.scores == pytest.approx(original_by_row[source_row], rel=1e-9, abs=1e-12)


def test_component_order_follows_selected_column_order() -> None:
    result = compute_pca(
        make_input(),
        make_params(column_indices=[2, 0], components=2),
    )
    assert result.available is True
    assert result.column_indices == [2, 0]
    assert result.column_titles == ["C", "A"]
    assert [item.column for item in result.loadings[0].loadings] == ["C", "A"]
    assert math.isfinite(result.eigenvalues[0].eigenvalue)
    json.dumps(result.model_dump(), allow_nan=False)


def test_pca_returns_unavailable_when_svd_fails(monkeypatch) -> None:
    import numpy as np

    from app.stats import pca as pca_module

    monkeypatch.setattr(
        pca_module.np.linalg,
        "svd",
        lambda *args, **kwargs: (_ for _ in ()).throw(np.linalg.LinAlgError()),
    )
    result = compute_pca(make_input(), make_params())
    assert result.available is False


def test_parallel_correlation_eigenvalues_raises_when_eigvalsh_fails(monkeypatch) -> None:
    import numpy as np

    from app.stats import pca_parallel

    monkeypatch.setattr(
        pca_parallel.np.linalg,
        "eigvalsh",
        lambda *args, **kwargs: (_ for _ in ()).throw(np.linalg.LinAlgError()),
    )
    with pytest.raises(ValueError):
        pca_parallel._correlation_eigenvalues(np.array([[1.0, 2.0], [3.0, 4.0]]))
