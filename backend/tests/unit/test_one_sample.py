from __future__ import annotations

import json
import math

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.stats.one_sample import (
    OneSampleColumnResult,
    OneSampleInput,
    OneSampleInputError,
    OneSampleParams,
    OneSampleResult,
    compute_one_sample,
)


def run_result(
    values: list[float | None | str], *, titles: list[str] | None = None, **params: object
) -> OneSampleResult:
    resolved = OneSampleParams(**params)  # type: ignore[arg-type]
    rows: list[list[str | None]] = []
    for value in values:
        if value is None or isinstance(value, str):
            rows.append([value])
        else:
            rows.append([str(value)])
    return compute_one_sample(
        OneSampleInput(
            table_id=1,
            table_name="Test",
            kind="column",
            column_titles=titles or ["Col"],
            rows=rows,
        ),
        resolved,
    )


def run_column(values: list[float | None | str], **params: object) -> OneSampleColumnResult:
    return run_result(values, **params).columns[0]


def test_known_wilcoxon_and_t_reference_values() -> None:
    zeros = run_column([5, 5, 6, 7, 8, 9, 5, 4], test="wilcoxon", null_value=5)
    assert zeros.wilcoxon is not None
    assert zeros.wilcoxon.statistic == 25.5
    assert zeros.wilcoxon.p_value == pytest.approx(0.1875, abs=1e-12)
    assert zeros.wilcoxon.zeros == 3
    assert zeros.wilcoxon.method == "exact"

    noties = run_column([1.2, 2.4, 3.1, 4.8, 5.5, 6.9, 7.2, 9.1], test="wilcoxon", null_value=5)
    assert noties.wilcoxon is not None
    assert noties.wilcoxon.statistic == 19
    assert noties.wilcoxon.p_value == pytest.approx(0.9453125, abs=1e-12)
    assert noties.wilcoxon.pseudo_median == pytest.approx(5.075)
    assert noties.wilcoxon.ci_lower == pytest.approx(2.4)
    assert noties.wilcoxon.ci_upper == pytest.approx(7.3)
    assert noties.wilcoxon.achieved_confidence_level == pytest.approx(0.9609375)
    assert noties.wilcoxon.ci_method == "exact"

    t_result = run_column([1, 2, 3, 4], test="t", null_value=2.5)
    assert t_result.t_test is not None
    assert t_result.t_test.available
    assert t_result.t_test.statistic == pytest.approx(0.0, abs=1e-12)
    assert t_result.t_test.p_value == pytest.approx(1.0)
    assert t_result.t_test.mean_difference == pytest.approx(0.0, abs=1e-12)
    assert t_result.t_test.effect_size == pytest.approx(0.0, abs=1e-12)


def test_empty_and_mixed_cells() -> None:
    result = run_result(["", None, "abc", "NaN", "inf", "1.5"], test="wilcoxon", null_value=0)
    column = result.columns[0]
    assert column.n == 1
    assert column.missing == 2
    assert column.non_numeric == 3
    assert column.mean == 1.5
    assert column.sd is None
    assert column.wilcoxon is not None
    assert column.wilcoxon.available
    assert column.wilcoxon.n_used == 1
    assert column.wilcoxon.statistic == 1
    assert any("non-numeric" in note for note in column.notes)
    statuses = {check.name: check.status for check in result.checks}
    assert statuses["Numeric data"] == "warning"
    assert statuses["At least 1 nonzero difference"] == "passed"


def test_empty_column_and_checks() -> None:
    result = run_result([], test="t")
    column = result.columns[0]
    assert column.n == 0
    assert column.t_test is not None and not column.t_test.available
    assert column.wilcoxon is None
    assert column.normality.available is False
    assert "no numeric values" in result.summary
    statuses = {check.name: check.status for check in result.checks}
    assert statuses["At least 2 numeric values"] == "failed"
    assert statuses["Nonzero standard deviation"] == "not_applicable"
    assert statuses["Approximately normal data"] == "not_applicable"


def test_single_and_constant_columns() -> None:
    single_t = run_column([7.2], test="t", null_value=5)
    assert single_t.t_test is not None and not single_t.t_test.available
    assert "Requires at least 2" in (single_t.t_test.note or "")

    single_w = run_column([7.2], test="wilcoxon", null_value=5)
    assert single_w.wilcoxon is not None
    assert single_w.wilcoxon.available
    assert single_w.wilcoxon.p_value == pytest.approx(1.0)
    assert single_w.wilcoxon.statistic == 1
    assert single_w.wilcoxon.ci_lower is None and single_w.wilcoxon.ci_upper is None

    constant_t = run_column([4, 4, 4, 4], test="t", null_value=5)
    assert constant_t.t_test is not None and not constant_t.t_test.available
    assert any("unavailable" in note for note in constant_t.notes)

    constant_result = run_result([4, 4, 4, 4], test="wilcoxon", null_value=5)
    constant_w = constant_result.columns[0]
    assert constant_w.wilcoxon is not None
    assert constant_w.wilcoxon.available
    assert constant_w.wilcoxon.statistic == 0
    assert constant_w.wilcoxon.ties is True
    assert constant_w.wilcoxon.ci_lower is None and constant_w.wilcoxon.ci_upper is None
    constant_statuses = {check.name: check.status for check in constant_result.checks}
    assert constant_statuses["Nonzero differences"] == "passed"

    all_zero_w = run_column([5, 5, 5], test="wilcoxon", null_value=5)
    assert all_zero_w.wilcoxon is not None
    assert all_zero_w.wilcoxon.n_used == 0
    assert all_zero_w.wilcoxon.zeros == 3
    statuses = {
        check.name: check.status
        for check in run_result([5, 5, 5], test="wilcoxon", null_value=5).checks
    }
    assert statuses["At least 1 nonzero difference"] == "warning"
    assert statuses["Nonzero differences"] == "warning"


def test_one_sided_t_and_wilcoxon_intervals() -> None:
    values = [1.2, 2.4, 3.1, 4.8, 5.5, 6.9, 7.2, 9.1]
    t_greater = run_column(values, test="t", null_value=5, alternative="greater")
    assert t_greater.t_test is not None
    assert t_greater.t_test.ci_lower is not None
    assert t_greater.t_test.ci_upper is None
    assert t_greater.t_test.mean_difference is not None
    assert t_greater.t_test.ci_lower < t_greater.t_test.mean_difference

    t_less = run_column(values, test="t", null_value=5, alternative="less")
    assert t_less.t_test is not None
    assert t_less.t_test.ci_lower is None
    assert t_less.t_test.ci_upper is not None
    assert t_less.t_test.mean_difference is not None
    assert t_less.t_test.ci_upper > t_less.t_test.mean_difference

    w_greater = run_column(values, test="wilcoxon", null_value=5, alternative="greater")
    assert w_greater.wilcoxon is not None
    assert w_greater.wilcoxon.p_value == pytest.approx(0.47265625)
    assert w_greater.wilcoxon.ci_lower is not None
    assert w_greater.wilcoxon.ci_upper is None

    w_less = run_column(values, test="wilcoxon", null_value=5, alternative="less")
    assert w_less.wilcoxon is not None
    assert w_less.wilcoxon.p_value == pytest.approx(0.578125)
    assert w_less.wilcoxon.ci_lower is None
    assert w_less.wilcoxon.ci_upper is not None


def test_wilcoxon_method_switches_at_n50_and_continuity_correction() -> None:
    values = list(range(1, 51))
    normal = run_column(values, test="wilcoxon", null_value=25)
    assert normal.wilcoxon is not None
    assert normal.wilcoxon.method == "normal_approximation"
    assert normal.wilcoxon.z is not None
    assert normal.wilcoxon.ci_method == "normal_approximation"

    no_correction = run_column(values, test="wilcoxon", null_value=25, continuity_correction=False)
    assert no_correction.wilcoxon is not None
    assert no_correction.wilcoxon.p_value != normal.wilcoxon.p_value
    assert no_correction.wilcoxon.ci_lower != normal.wilcoxon.ci_lower

    exact = run_column(values[:49], test="wilcoxon", null_value=25)
    assert exact.wilcoxon is not None
    assert exact.wilcoxon.method == "exact"
    assert exact.wilcoxon.z is None
    assert exact.wilcoxon.ci_method == "normal_approximation"


def test_zero_mean_and_symmetry_not_applicable_checks() -> None:
    result = run_result([-1, 0, 1], test="wilcoxon", null_value=0)
    statuses = {check.name: check.status for check in result.checks}
    assert statuses["Numeric data"] == "passed"
    assert statuses["At least 1 nonzero difference"] == "passed"
    assert statuses["Nonzero differences"] == "passed"
    assert statuses["Symmetry of differences"] == "not_applicable"
    assert "symmetrically" in next(
        check.detail for check in result.checks if check.name == "Symmetry of differences"
    )


def test_params_are_echoed_and_summary_is_plain_language() -> None:
    params = OneSampleParams(
        test="wilcoxon",
        null_value=2.5,
        alternative="greater",
        confidence_level=0.9,
        alpha=0.01,
        continuity_correction=False,
    )
    result = run_result([1.2, 2.4, 3.1, 4.8, 5.5, 6.9], **params.model_dump())
    assert result.params == params
    assert result.params.model_dump() == {
        "test": "wilcoxon",
        "null_value": 2.5,
        "alternative": "greater",
        "confidence_level": 0.9,
        "alpha": 0.01,
        "continuity_correction": False,
    }
    assert "Wilcoxon signed-rank test" in result.summary
    assert "greater than" in result.summary
    assert '"Col"' in result.summary
    json.dumps(result.model_dump(), allow_nan=False)


def test_rejects_non_column_tables_and_empty_schema() -> None:
    for kind in ("xy", "grouped"):
        with pytest.raises(OneSampleInputError, match="Column tables"):
            compute_one_sample(
                OneSampleInput(
                    table_id=1,
                    table_name="Not column",
                    kind=kind,
                    column_titles=["A"],
                    rows=[["1"]],
                ),
                OneSampleParams(),
            )
    with pytest.raises(OneSampleInputError, match="no columns"):
        compute_one_sample(
            OneSampleInput(
                table_id=1,
                table_name="No columns",
                kind="column",
                column_titles=[],
                rows=[],
            ),
            OneSampleParams(),
        )


def test_extreme_finite_values_remain_json_safe() -> None:
    for test_name in ("t", "wilcoxon"):
        result = run_result(
            [1e308, 1.2e308, 0.8e308, 1.1e308, 5e-324, 2e-320],
            test=test_name,
            null_value=1e308,
        )
        json.dumps(result.model_dump(), allow_nan=False)
        column = result.columns[0]
        for value in (column.mean, column.sd, column.median):
            assert value is None or math.isfinite(value)
        if test_name == "t":
            assert column.t_test is not None
            for value in (
                column.t_test.statistic,
                column.t_test.p_value,
                column.t_test.mean_difference,
                column.t_test.effect_size,
            ):
                assert value is None or math.isfinite(value)
        else:
            assert column.wilcoxon is not None
            for value in (
                column.wilcoxon.statistic,
                column.wilcoxon.p_value,
                column.wilcoxon.effect_size,
                column.wilcoxon.pseudo_median,
            ):
                assert value is None or math.isfinite(value)


def _optional_close(
    left: float | None,
    right: float | None,
    *,
    rel: float = 1e-8,
    abs: float = 1e-9,
) -> None:
    if left is None or right is None:
        assert left is right
        return
    assert left == pytest.approx(right, rel=rel, abs=abs)


def _p_close(left: float | None, right: float | None) -> None:
    _optional_close(left, right, rel=1e-4, abs=1e-6)


FLOATS = st.floats(
    min_value=-1000,
    max_value=1000,
    allow_nan=False,
    allow_infinity=False,
    allow_subnormal=False,
)


@settings(max_examples=50, deadline=None)
@given(values=st.lists(FLOATS, min_size=2, max_size=15))
def test_properties_permutation_invariance_and_bounds(values: list[float]) -> None:
    for test_name in ("t", "wilcoxon"):
        first = run_result(values, test=test_name, null_value=1.5)
        second = run_result(list(reversed(values)), test=test_name, null_value=1.5)
        json.dumps(first.model_dump(), allow_nan=False)
        for field in ("mean", "sd", "median"):
            _optional_close(getattr(first.columns[0], field), getattr(second.columns[0], field))
        if test_name == "t":
            a = first.columns[0].t_test
            b = second.columns[0].t_test
            assert a is not None and b is not None
            assert a.available == b.available
            if a.available:
                _optional_close(a.statistic, b.statistic)
                _p_close(a.p_value, b.p_value)
                _optional_close(a.mean_difference, b.mean_difference)
                _optional_close(a.effect_size, b.effect_size)
                _optional_close(a.ci_lower, b.ci_lower)
                _optional_close(a.ci_upper, b.ci_upper)
                assert a.p_value is not None and 0.0 <= a.p_value <= 1.0
        else:
            a = first.columns[0].wilcoxon
            b = second.columns[0].wilcoxon
            assert a is not None and b is not None
            assert a.available == b.available
            if a.available:
                _optional_close(a.statistic, b.statistic)
                _p_close(a.p_value, b.p_value)
                _optional_close(a.effect_size, b.effect_size)
                _optional_close(a.pseudo_median, b.pseudo_median, rel=1e-6, abs=1e-6)
                assert a.p_value is not None and 0.0 <= a.p_value <= 1.0
                if a.ci_method == "exact" and a.ci_lower is not None and a.ci_upper is not None:
                    assert a.ci_lower <= a.ci_upper
                    if a.pseudo_median is not None:
                        eps = 1e-7 * max(1.0, abs(a.pseudo_median))
                        assert a.ci_lower - eps <= a.pseudo_median <= a.ci_upper + eps


@settings(max_examples=40, deadline=None)
@given(
    values=st.lists(FLOATS, min_size=2, max_size=12),
    null_value=FLOATS,
    multiplier=st.sampled_from([2.0, 4.0]),
)
def test_properties_scale_equivariance(
    values: list[float], null_value: float, multiplier: float
) -> None:
    for test_name in ("t", "wilcoxon"):
        base = run_result(values, test=test_name, null_value=null_value)
        scaled = run_result(
            [value * multiplier for value in values],
            test=test_name,
            null_value=null_value * multiplier,
        )
        a = base.columns[0]
        b = scaled.columns[0]
        if test_name == "t":
            assert a.t_test is not None and b.t_test is not None
            assert a.t_test.available == b.t_test.available
            if a.t_test.available:
                _p_close(a.t_test.p_value, b.t_test.p_value)
                _optional_close(a.t_test.statistic, b.t_test.statistic, rel=1e-9, abs=1e-9)
                assert b.t_test.mean_difference == pytest.approx(
                    (a.t_test.mean_difference or 0.0) * multiplier,
                    rel=1e-8,
                    abs=1e-8 * multiplier,
                )
                _optional_close(a.t_test.effect_size, b.t_test.effect_size, rel=1e-8, abs=1e-8)
                if a.t_test.ci_lower is not None and b.t_test.ci_lower is not None:
                    assert b.t_test.ci_lower == pytest.approx(
                        a.t_test.ci_lower * multiplier, rel=1e-8, abs=1e-8 * multiplier
                    )
                if a.t_test.ci_upper is not None and b.t_test.ci_upper is not None:
                    assert b.t_test.ci_upper == pytest.approx(
                        a.t_test.ci_upper * multiplier, rel=1e-8, abs=1e-8 * multiplier
                    )
        else:
            assert a.wilcoxon is not None and b.wilcoxon is not None
            assert a.wilcoxon.available == b.wilcoxon.available
            if a.wilcoxon.available:
                _p_close(a.wilcoxon.p_value, b.wilcoxon.p_value)
                if a.wilcoxon.statistic is not None and b.wilcoxon.statistic is not None:
                    assert a.wilcoxon.statistic == pytest.approx(
                        b.wilcoxon.statistic, rel=1e-9, abs=1e-9
                    )
                if a.wilcoxon.pseudo_median is not None and b.wilcoxon.pseudo_median is not None:
                    assert b.wilcoxon.pseudo_median == pytest.approx(
                        a.wilcoxon.pseudo_median * multiplier,
                        rel=1e-8,
                        abs=1e-8 * multiplier,
                    )
                if a.wilcoxon.effect_size is not None and b.wilcoxon.effect_size is not None:
                    _optional_close(
                        a.wilcoxon.effect_size,
                        b.wilcoxon.effect_size,
                        rel=1e-8,
                        abs=1e-8,
                    )
