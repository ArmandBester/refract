from __future__ import annotations

import json
import math

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from pydantic import ValidationError

from app.stats.rout import (
    RoutColumnResult,
    RoutInput,
    RoutInputError,
    RoutParams,
    RoutResult,
    compute_rout,
)


def run_result(
    values: list[float | None | str], *, titles: list[str] | None = None, **params: object
) -> RoutResult:
    rows: list[list[str | None]] = []
    for value in values:
        if value is None or isinstance(value, str):
            rows.append([value])
        else:
            rows.append([str(value)])
    return compute_rout(
        RoutInput(
            table_id=1,
            table_name="Test",
            kind="column",
            column_titles=titles or ["Col"],
            rows=rows,
        ),
        RoutParams(**params),  # type: ignore[arg-type]
    )


def run_column(values: list[float | None | str], **params: object) -> RoutColumnResult:
    return run_result(values, **params).columns[0]


def test_known_rout_reference_examples() -> None:
    packaged = run_column([48, 52, 49, 51, 50, 53, 47, 80], q=0.01)
    assert packaged.available
    assert packaged.n == 8
    assert packaged.outlier_count == 1
    assert packaged.robust_center == pytest.approx(50.103349, abs=1e-4)
    assert packaged.rsdr == pytest.approx(3.110002, rel=1e-4)
    assert packaged.points[-1].is_outlier is True
    assert packaged.points[-1].row_index == 7
    assert packaged.points[-1].tested is True
    assert packaged.trimmed_n == 7
    assert packaged.trimmed_mean == pytest.approx(50.0)
    assert packaged.trimmed_sd == pytest.approx(math.sqrt(28.0 / 6.0))
    assert packaged.trimmed_sem == pytest.approx(math.sqrt(28.0 / 6.0) / math.sqrt(7))

    clean = run_column([10.1, 9.8, 10.3, 9.9, 10.0, 10.2, 25.0, 9.7, 10.4, 9.6], q=0.01)
    assert clean.available
    assert clean.outlier_count == 1
    flagged = [point for point in clean.points if point.is_outlier]
    assert [point.value for point in flagged] == [25.0]
    assert flagged[0].row_index == 6

    no_outliers = run_column([1.2, 1.4, 1.1, 1.3, 1.5, 1.2, 1.4, 1.3, 1.2, 1.35], q=0.01)
    assert no_outliers.available
    assert no_outliers.outlier_count == 0
    assert no_outliers.trimmed_n == no_outliers.n
    assert no_outliers.trimmed_mean == pytest.approx(1.295)
    assert no_outliers.notes == []


def test_tied_boundary_flags_all_tied_residuals() -> None:
    result = run_result([10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 100, 100], q=0.01)
    column = result.columns[0]
    assert column.available
    assert column.outlier_count == 2
    assert [point.is_outlier for point in column.points].count(True) == 2
    flagged = [point for point in column.points if point.is_outlier]
    assert all(point.value == 100 for point in flagged)
    assert any(point.tested for point in flagged)
    assert any("tied" in note.lower() or "boundary" in note.lower() for note in column.notes)


def test_empty_mixed_and_short_columns() -> None:
    result = run_result(["", None, "abc", "NaN", "inf", "1.5"], q=0.05)
    column = result.columns[0]
    assert column.n == 1
    assert column.missing == 2
    assert column.non_numeric == 3
    assert column.available is False
    assert column.note == "Requires at least 3 numeric values"
    assert column.robust_center is None
    assert column.rsdr is None
    assert column.df is None
    assert column.points == []
    assert column.outlier_count == 0
    assert column.trimmed_n == 0
    assert any("non-numeric" in note for note in column.notes)
    statuses = {check.name: check.status for check in result.checks}
    assert statuses["Numeric data"] == "warning"
    assert statuses["At least 3 numeric values"] == "warning"

    short = run_column([1, 2], q=0.05)
    assert short.available is False
    assert short.note == "Requires at least 3 numeric values"

    three = run_column([1, 2, 100], q=0.05)
    assert three.available
    assert three.df == 2
    assert three.outlier_count == 0


def test_constant_and_degenerate_spread_are_unavailable() -> None:
    constant = run_column([4, 4, 4, 4, 4], q=0.01)
    assert constant.available is False
    assert constant.note == "All values are identical; ROUT is undefined"
    assert constant.outlier_count == 0

    degenerate = run_column([5, 5, 5, 5, 5, 5, 5, 5, 100], q=0.01)
    assert degenerate.available is False
    assert degenerate.note == "Robust spread could not be computed for these data"
    assert degenerate.robust_center is None
    assert degenerate.rsdr is None

    result = run_result([4, 4, 4, 4], q=0.01)
    statuses = {check.name: check.status for check in result.checks}
    assert statuses["Variable data"] == "warning"


def test_params_are_echoed_and_q_changes_sensitivity() -> None:
    values = [10.0, 10.2, 9.8, 10.1, 9.9, 10.0, 50.0, -30.0, 10.3, 9.7, 10.2, 9.8]
    strict = run_result(values, q=0.01)
    loose = run_result(values, q=0.1)
    assert strict.params == RoutParams(q=0.01)
    assert loose.params == RoutParams(q=0.1)
    assert strict.columns[0].q == 0.01
    assert loose.columns[0].q == 0.1
    assert loose.columns[0].outlier_count >= strict.columns[0].outlier_count
    strict_flags = {p.row_index for p in strict.columns[0].points if p.is_outlier}
    loose_flags = {p.row_index for p in loose.columns[0].points if p.is_outlier}
    assert strict_flags <= loose_flags
    assert '"Col"' in strict.summary
    assert "Q = 0.01" in strict.summary
    assert "Q = 0.1" in loose.summary
    json.dumps(strict.model_dump(), allow_nan=False)
    json.dumps(loose.model_dump(), allow_nan=False)

    with pytest.raises(ValidationError):
        RoutParams(q=0.0)
    with pytest.raises(ValidationError):
        RoutParams(q=1.0)


def test_rejects_non_column_tables_and_empty_schema() -> None:
    for kind in ("xy", "grouped"):
        with pytest.raises(RoutInputError, match="Column tables"):
            compute_rout(
                RoutInput(
                    table_id=1,
                    table_name="Not column",
                    kind=kind,
                    column_titles=["A"],
                    rows=[["1"]],
                ),
                RoutParams(),
            )
    with pytest.raises(RoutInputError, match="no columns"):
        compute_rout(
            RoutInput(
                table_id=1,
                table_name="No columns",
                kind="column",
                column_titles=[],
                rows=[],
            ),
            RoutParams(),
        )


def test_extreme_finite_values_remain_json_safe() -> None:
    result = run_result(
        [1e308, 1.1e308, 0.9e308, 1.05e308, -1e308, 1.02e308, 0.98e308],
        q=0.05,
    )
    json.dumps(result.model_dump(), allow_nan=False)
    column = result.columns[0]
    assert column.available
    assert column.robust_center is not None and math.isfinite(column.robust_center)
    assert column.rsdr is not None and math.isfinite(column.rsdr)
    for point in column.points:
        assert math.isfinite(point.value)
        assert point.residual is None or math.isfinite(point.residual)
        if point.tested:
            assert point.p_value is not None and 0.0 <= point.p_value <= 1.0
            assert point.t_ratio is not None and math.isfinite(point.t_ratio)
    for value in (column.trimmed_mean, column.trimmed_sd, column.trimmed_sem):
        assert value is None or math.isfinite(value)

    wide = run_result([-1.7e308, 0.0, 1.7e308], q=0.05)
    json.dumps(wide.model_dump(), allow_nan=False)
    assert wide.columns[0].available is False
    assert wide.columns[0].note == "Robust center or spread exceeds the representable range"


def test_multiple_columns_and_summary() -> None:
    result = compute_rout(
        RoutInput(
            table_id=1,
            table_name="Multi",
            kind="column",
            column_titles=["A", "B"],
            rows=[["1", "10"], ["2", "11"], ["3", "12"], ["4", "13"], ["100", ""]],
        ),
        RoutParams(q=0.05),
    )
    assert [column.title for column in result.columns] == ["A", "B"]
    a, b = result.columns
    assert a.available and a.outlier_count == 1
    assert a.points[-1].row_index == 4
    assert b.available and b.outlier_count == 0
    assert b.missing == 1
    assert "A" in result.summary and "B" in result.summary
    check_names = [check.name for check in result.checks]
    assert check_names == [
        "Numeric data",
        "At least 3 numeric values",
        "Variable data",
        "At least 4 numeric values (3 degrees of freedom)",
        "Gaussian scatter apart from outliers",
    ]


def _optional_close(
    left: float | None,
    right: float | None,
    *,
    rel: float = 1e-7,
    abs_: float = 1e-8,
) -> None:
    if left is None or right is None:
        assert left is right
        return
    assert left == pytest.approx(right, rel=rel, abs=abs_)


FLOATS = st.floats(
    min_value=-1000,
    max_value=1000,
    allow_nan=False,
    allow_infinity=False,
    allow_subnormal=False,
)


@settings(max_examples=50, deadline=None)
@given(values=st.lists(FLOATS, min_size=3, max_size=20))
def test_properties_permutation_invariance(values: list[float]) -> None:
    first = run_column(values, q=0.05)
    second = run_column(list(reversed(values)), q=0.05)
    assert first.available == second.available
    if not first.available:
        return
    _optional_close(first.robust_center, second.robust_center)
    _optional_close(first.rsdr, second.rsdr)
    assert first.outlier_count == second.outlier_count
    assert first.trimmed_n == second.trimmed_n
    _optional_close(first.trimmed_mean, second.trimmed_mean)
    _optional_close(first.trimmed_sd, second.trimmed_sd)
    _optional_close(first.trimmed_sem, second.trimmed_sem)
    first_outliers = sorted(p.value for p in first.points if p.is_outlier)
    second_outliers = sorted(p.value for p in second.points if p.is_outlier)
    assert first_outliers == pytest.approx(second_outliers, rel=1e-9, abs=1e-9)


@settings(max_examples=40, deadline=None)
@given(
    values=st.lists(FLOATS, min_size=3, max_size=15),
    multiplier=st.sampled_from([2.0, 4.0]),
)
def test_properties_scale_equivariance(values: list[float], multiplier: float) -> None:
    base = run_column(values, q=0.05)
    scaled = run_column([value * multiplier for value in values], q=0.05)
    assert base.available == scaled.available
    if not base.available:
        return
    assert scaled.robust_center == pytest.approx(
        (base.robust_center or 0.0) * multiplier, rel=1e-7, abs=1e-7 * multiplier
    )
    assert scaled.rsdr == pytest.approx(
        (base.rsdr or 0.0) * multiplier, rel=1e-7, abs=1e-7 * multiplier
    )
    assert base.outlier_count == scaled.outlier_count
    assert [p.is_outlier for p in base.points] == [p.is_outlier for p in scaled.points]
    assert [p.tested for p in base.points] == [p.tested for p in scaled.points]
    _optional_close(
        scaled.trimmed_mean,
        None if base.trimmed_mean is None else base.trimmed_mean * multiplier,
        rel=1e-7,
        abs_=1e-7 * multiplier,
    )
    _optional_close(
        scaled.trimmed_sd,
        None if base.trimmed_sd is None else base.trimmed_sd * multiplier,
        rel=1e-7,
        abs_=1e-7 * multiplier,
    )
    _optional_close(
        scaled.trimmed_sem,
        None if base.trimmed_sem is None else base.trimmed_sem * multiplier,
        rel=1e-7,
        abs_=1e-7 * multiplier,
    )


@settings(max_examples=80, deadline=None)
@given(values=st.lists(FLOATS, min_size=1, max_size=25))
def test_properties_invariants_and_output_bounds(values: list[float]) -> None:
    result = run_column(values, q=0.05)
    json.dumps(result.model_dump(), allow_nan=False)
    assert result.q == 0.05
    if not result.available:
        assert result.note is not None
        assert result.points == []
        return
    assert result.robust_center is not None and math.isfinite(result.robust_center)
    assert result.rsdr is not None and result.rsdr > 0
    assert len(result.points) == result.n
    assert result.outlier_count == sum(point.is_outlier for point in result.points)
    assert result.trimmed_n == result.n - result.outlier_count
    assert result.df == result.n - 1
    for position, point in enumerate(result.points):
        assert point.row_index == position
        if point.tested:
            assert point.t_ratio is not None and point.t_ratio >= 0
            assert point.p_value is not None and 0.0 <= point.p_value <= 1.0
            assert point.threshold is not None and 0.0 < point.threshold <= 0.05
        else:
            assert point.t_ratio is None
            assert point.p_value is None
            assert point.threshold is None
            if point.is_outlier:
                assert any("tied" in note.lower() for note in result.notes)
    tested = sum(point.tested for point in result.points)
    assert 1 <= tested <= max(1, (3 * result.n) // 10)
    if result.available:
        strict = run_column(values, q=0.01)
        if strict.available:
            strict_flags = {p.row_index for p in strict.points if p.is_outlier}
            loose_flags = {p.row_index for p in result.points if p.is_outlier}
            assert strict_flags <= loose_flags
