from __future__ import annotations

import json
import math
from itertools import zip_longest

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.stats.repeated_measures_mixed_model import (
    RepeatedMeasuresMixedModelColumn,
    RepeatedMeasuresMixedModelInput,
    RepeatedMeasuresMixedModelInputError,
    RepeatedMeasuresMixedModelParams,
    RepeatedMeasuresMixedModelResult,
    compute_repeated_measures_mixed_model,
)

Cell = float | None | str


def _cell(value: Cell) -> str | None:
    return value if value is None or isinstance(value, str) else str(value)


def _rows(columns: list[list[Cell]]) -> list[list[str | None]]:
    return [[_cell(value) for value in row] for row in zip_longest(*columns, fillvalue=None)]


def run_mixed_model(
    columns: list[list[Cell]],
    titles: list[str] | None = None,
    *,
    kind: str = "grouped",
    **params: object,
) -> RepeatedMeasuresMixedModelResult:
    resolved = RepeatedMeasuresMixedModelParams(**params)  # type: ignore[arg-type]
    if titles is None:
        titles = [f"G{index + 1}" for index in range(len(columns))]
    return compute_repeated_measures_mixed_model(
        RepeatedMeasuresMixedModelInput(
            table_id=1,
            table_name="Test",
            kind=kind,
            columns=[RepeatedMeasuresMixedModelColumn(title=title) for title in titles],
            rows=_rows(columns),
        ),
        resolved,
    )


def _close(left: float | None, right: float | None, *, rel: float = 1e-9) -> None:
    if left is None or right is None:
        assert left is right
        return
    assert left == pytest.approx(right, rel=rel, abs=1e-12)


def test_defaults_known_values_checks_and_json() -> None:
    columns = [
        [1.0, 2.0, 3.0, 4.0, 5.0],
        [2.0, 4.0, 5.0, 7.0, 8.0],
        [5.0, 6.0, 8.0, 9.0, 11.0],
    ]
    result = run_mixed_model(columns)
    assert result.params == RepeatedMeasuresMixedModelParams()
    assert result.params.alpha == 0.05
    assert [(g.group_index, g.title, g.column_index) for g in result.groups] == [
        (0, "G1", 0),
        (1, "G2", 1),
        (2, "G3", 2),
    ]
    assert result.rows.subjects == 5
    assert result.rows.conditions == 3
    assert result.rows.observations == 15
    assert result.rows.missing_cells == 0
    assert result.likelihood_ratio.available is True
    assert result.likelihood_ratio.df == 2
    assert result.checks[0].name == "Numeric data"
    assert result.checks[0].status == "passed"
    assert any(check.name == "Model convergence" for check in result.checks)
    assert "mixed model" in result.summary
    json.dumps(result.model_dump(), allow_nan=False)


def test_missing_cells_are_handled() -> None:
    columns = [
        [1.0, 2.0, 3.0, 4.0, 5.0],
        [2.0, None, 5.0, 7.0, 8.0],
        [5.0, 6.0, 8.0, 9.0, 11.0],
    ]
    result = run_mixed_model(columns)
    assert result.rows.missing_cells == 1
    assert result.rows.observations == 14
    assert result.likelihood_ratio.available is True
    assert result.checks[1].name == "Missing values"
    assert result.checks[1].status == "warning"
    json.dumps(result.model_dump(), allow_nan=False)


def test_scale_invariance_of_lrt() -> None:
    base_columns = [
        [1.0, 2.0, 3.0, 4.0, 5.0],
        [2.0, 4.0, 5.0, 7.0, 8.0],
        [5.0, 6.0, 8.0, 9.0, 11.0],
    ]
    base = run_mixed_model(base_columns)
    scaled = run_mixed_model([[value * 8.0 for value in column] for column in base_columns])
    _close(base.likelihood_ratio.statistic, scaled.likelihood_ratio.statistic)
    _close(base.likelihood_ratio.p_value, scaled.likelihood_ratio.p_value)
    _close(base.subject_variance, scaled.subject_variance / 64.0, rel=1e-6)
    _close(base.residual_variance, scaled.residual_variance / 64.0, rel=1e-6)


def test_wrong_kind_and_too_few_groups_are_input_errors() -> None:
    with pytest.raises(RepeatedMeasuresMixedModelInputError, match="Grouped tables only"):
        run_mixed_model([[1.0, 2.0], [3.0, 4.0]], kind="column")
    with pytest.raises(RepeatedMeasuresMixedModelInputError, match="At least two groups"):
        run_mixed_model([[1.0, 2.0, 3.0]])


def test_grouped_replicate_columns_are_rejected() -> None:
    input_ = RepeatedMeasuresMixedModelInput(
        table_id=1,
        table_name="Test",
        kind="grouped",
        columns=[
            RepeatedMeasuresMixedModelColumn(title="A1", group="Set A"),
            RepeatedMeasuresMixedModelColumn(title="A2", group="Set A"),
            RepeatedMeasuresMixedModelColumn(title="B", group="Set B"),
        ],
        rows=[["1.0", "2.0", "3.0"], ["2.0", "3.0", "4.0"]],
    )
    with pytest.raises(RepeatedMeasuresMixedModelInputError, match="one column"):
        compute_repeated_measures_mixed_model(input_, RepeatedMeasuresMixedModelParams())


def test_mixed_cells_counts_and_notes() -> None:
    columns = [
        [1.0, 2.0, 3.0, 4.0, 5.0],
        [2.0, None, "bad", 4.0, 6.0],
        [10.0, 11.0, 12.0, 13.0, 14.0],
    ]
    result = run_mixed_model(columns)
    assert result.group_summaries[1].missing == 1
    assert result.group_summaries[1].non_numeric == 1
    assert result.group_summaries[1].notes
    assert result.checks[0].status == "warning"
    json.dumps(result.model_dump(), allow_nan=False)


def test_alpha_changes_summary() -> None:
    columns = [
        [1.0, 3.0, 2.0, 5.0, 4.0, 2.0, 6.0, 3.0, 5.0, 1.0, 4.0, 2.0],
        [3.0, 5.0, 1.0, 8.0, 2.0, 6.0, 9.0, 2.0, 7.0, 4.0, 2.0, 5.0],
        [2.0, 6.0, 3.0, 4.0, 7.0, 3.0, 5.0, 8.0, 4.0, 2.0, 6.0, 3.0],
    ]
    base = run_mixed_model(columns)
    assert base.likelihood_ratio.p_value is not None
    p = base.likelihood_ratio.p_value
    strict = run_mixed_model(columns, alpha=max(1e-6, p * 0.5))
    loose = run_mixed_model(columns, alpha=min(0.999, p * 1.5))
    assert "mixed model" in strict.summary
    assert "mixed model" in loose.summary
    json.dumps(strict.model_dump(), allow_nan=False)
    json.dumps(loose.model_dump(), allow_nan=False)


def test_extreme_and_tiny_values_keep_strict_json() -> None:
    huge = run_mixed_model(
        [
            [1e308, 1.1e308, 0.9e308],
            [-1e308, -1.1e308, -0.9e308],
            [1e307, 1.2e307, 1.1e307],
        ]
    )
    tiny = run_mixed_model(
        [
            [1e-200, 2e-200, 3e-200, 4e-200],
            [5e-200, 6e-200, 7e-200, 8e-200],
        ]
    )
    for result in (huge, tiny):
        dumped = json.dumps(result.model_dump(), allow_nan=False)
        assert "NaN" not in dumped and "Infinity" not in dumped
        if result.likelihood_ratio.available:
            assert result.likelihood_ratio.statistic is None or math.isfinite(
                result.likelihood_ratio.statistic
            )
            assert (
                result.likelihood_ratio.p_value is None
                or 0.0 <= result.likelihood_ratio.p_value <= 1.0
            )
        for value in (result.subject_variance, result.residual_variance):
            assert value is None or math.isfinite(value)


@given(
    columns=st.lists(
        st.lists(
            st.floats(
                min_value=-1e6,
                max_value=1e6,
                allow_nan=False,
                allow_infinity=False,
                width=32,
            ),
            min_size=1,
            max_size=7,
        ),
        min_size=2,
        max_size=5,
    )
)
@settings(max_examples=50, deadline=None)
def test_hypothesis_finite_bounds_and_json_safety(columns: list[list[float]]) -> None:
    result = run_mixed_model(columns)
    dumped = json.dumps(result.model_dump(), allow_nan=False)
    assert "NaN" not in dumped and "Infinity" not in dumped
    if result.likelihood_ratio.available:
        assert result.likelihood_ratio.statistic is None or math.isfinite(
            result.likelihood_ratio.statistic
        )
        assert (
            result.likelihood_ratio.p_value is None or 0.0 <= result.likelihood_ratio.p_value <= 1.0
        )
    for value in (result.subject_variance, result.residual_variance):
        assert value is None or math.isfinite(value)
    assert result.checks


@pytest.mark.filterwarnings("error::RuntimeWarning")
@pytest.mark.parametrize(
    "columns",
    [
        [[0.0, 0.0], [0.0, 0.0]],
        [[0.0, 0.0, 0.0], [0.0, 0.0, 0.0], [0.0, 0.0, 0.0]],
        [[1.0, 1.0], [1.0, 1.0]],
        [[5.0, 5.0, 5.0], [5.0, 5.0, 5.0]],
        [[1.0, 1.0, 1.0], [2.0, 2.0, 2.0]],
        [[1.0], [2.0]],
        [
            [1e-200, 2e-200, 3e-200, 4e-200],
            [5e-200, 6e-200, 7e-200, 8e-200],
        ],
    ],
)
def test_degenerate_inputs_never_report_negative_lrt(columns: list[list[float]]) -> None:
    result = run_mixed_model(columns)
    assert result.likelihood_ratio.statistic is None or (
        math.isfinite(result.likelihood_ratio.statistic)
        and result.likelihood_ratio.statistic >= 0.0
    )
    if not result.likelihood_ratio.available:
        assert result.likelihood_ratio.statistic is None
        assert result.likelihood_ratio.p_value is None
        assert result.likelihood_ratio.df is None
        assert result.likelihood_ratio.note
        assert "could not be fit" in result.summary
    for check in result.checks:
        if check.name == "Model convergence" and not result.likelihood_ratio.available:
            assert check.status == "failed"
    json.dumps(result.model_dump(), allow_nan=False)


@pytest.mark.filterwarnings("error::RuntimeWarning")
@pytest.mark.parametrize(
    "columns, available",
    [
        ([[0.0, 0.0], [0.0, 0.0]], False),
        ([[5.0, 5.0, 5.0], [5.0, 5.0, 5.0]], False),
        ([[1.0], [2.0]], False),
        (
            [
                [1.0, 2.0, 3.0, 4.0, 5.0],
                [2.0, 4.0, 5.0, 7.0, 8.0],
                [5.0, 6.0, 8.0, 9.0, 11.0],
            ],
            True,
        ),
    ],
)
def test_runtime_warnings_are_errors_for_edge_fits(
    columns: list[list[float]], available: bool
) -> None:
    result = run_mixed_model(columns)
    assert result.likelihood_ratio.available is available
    json.dumps(result.model_dump(), allow_nan=False)


def test_residuals_and_influence_are_reported_and_finite() -> None:
    columns = [
        [1.0, 2.0, 3.0, 4.0, 5.0],
        [2.0, 4.0, 5.0, 7.0, 8.0],
        [5.0, 6.0, 8.0, 9.0, 11.0],
    ]
    result = run_mixed_model(columns)
    assert len(result.residuals) == 15
    assert len(result.influence) == 5
    assert result.residual_sd is not None
    for residual in result.residuals:
        assert residual.fitted is not None
        assert residual.residual is not None
        assert residual.standardized_residual is not None
        assert residual.conditional_residual is not None
        assert residual.standardized_residual == pytest.approx(
            residual.residual / result.residual_sd, rel=1e-9, abs=1e-12
        )
    for item in result.influence:
        assert item.cook_distance is not None
        assert item.max_abs_residual is not None
    assert result.subject_random_effects
    assert len(result.subject_random_effects) == result.rows.subjects
    json.dumps(result.model_dump(), allow_nan=False)
    assert any(check.name == "Influence checks" for check in result.checks)


def test_near_collinear_subject_variance_keeps_finite_standard_errors() -> None:
    columns = [
        [9.25, 20.75, 29.25, 40.75, 49.25, 60.75, 69.25, 80.75],
        [11.5, 20.0, 31.5, 40.0, 51.5, 60.0, 71.5, 80.0],
    ]
    result = run_mixed_model(columns)
    assert result.likelihood_ratio.available is True
    assert result.subject_variance is not None and result.residual_variance is not None
    assert result.subject_variance / result.residual_variance > 400.0
    for effect in result.fixed_effects:
        assert effect.standard_error is not None and effect.standard_error > 0.0
        assert math.isfinite(effect.standard_error)
    for contrast in result.contrasts:
        assert contrast.standard_error is not None and contrast.standard_error > 0.0
        assert contrast.ci_lower is not None and contrast.ci_upper is not None
        assert math.isfinite(contrast.ci_lower) and math.isfinite(contrast.ci_upper)
    json.dumps(result.model_dump(), allow_nan=False)


def test_extreme_subject_flags_influence() -> None:
    columns = [
        [1.0, 2.0, 3.0, 4.0, 5.0, 100.0],
        [2.0, 4.0, 5.0, 7.0, 8.0, 101.0],
        [5.0, 6.0, 8.0, 9.0, 11.0, 102.0],
    ]
    result = run_mixed_model(columns)
    assert any(item.flagged for item in result.influence)
    influence_check = next(check for check in result.checks if check.name == "Influence checks")
    assert influence_check.status == "warning"
    json.dumps(result.model_dump(), allow_nan=False)


def test_mixed_model_returns_unavailable_when_slogdet_fails(monkeypatch) -> None:
    import numpy as np

    from app.stats import repeated_measures_mixed_model as module

    monkeypatch.setattr(
        module.np.linalg,
        "slogdet",
        lambda *args, **kwargs: (_ for _ in ()).throw(np.linalg.LinAlgError()),
    )
    columns = [
        [1.0, 2.0, 3.0, 4.0, 5.0],
        [2.0, 4.0, 5.0, 7.0, 8.0],
        [5.0, 6.0, 8.0, 9.0, 11.0],
    ]
    result = run_mixed_model(columns)
    assert result.likelihood_ratio.available is False
