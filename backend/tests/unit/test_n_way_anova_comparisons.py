from __future__ import annotations

import json
import math

import pytest
from pydantic import ValidationError

from app.stats.n_way_anova import (
    NWayAnovaColumn,
    NWayAnovaInput,
    NWayAnovaInputError,
)
from app.stats.n_way_anova_comparisons import (
    MAX_COMPARISONS,
    NWayAnovaComparisonRequest,
    NWayAnovaComparisonsParams,
    compute_n_way_anova_comparisons,
)
from app.stats.n_way_anova_design import MAX_DESIGN_COLUMNS
from app.stats.n_way_anova_means import (
    NWayAnovaMeansParams,
    compute_n_way_anova_means,
)

COLUMNS = [
    NWayAnovaColumn(title="Y", role="value"),
    NWayAnovaColumn(title="A", role="value"),
    NWayAnovaColumn(title="B", role="value"),
    NWayAnovaColumn(title="C", role="value"),
]


def _balanced_rows(
    a_levels: tuple[str, ...] = ("a1", "a2"),
    b_levels: tuple[str, ...] = ("b1", "b2"),
    c_levels: tuple[str, ...] = ("c1", "c2"),
) -> list[list[str | None]]:
    rows: list[list[str | None]] = []
    index = 0
    for a in a_levels:
        for b in b_levels:
            for c in c_levels:
                for rep in range(2):
                    value = (
                        10.0
                        + a_levels.index(a) * 2.2
                        + (b_levels.index(b)) * 1.7
                        + (c_levels.index(c)) * 1.1
                        + (0.6 if a == a_levels[-1] and b == b_levels[-1] else 0.0)
                        + (rep - 0.5) * (0.8 + 0.07 * index)
                    )
                    rows.append([f"{value:.12g}", a, b, c])
                    index += 1
    return rows


def _make_input(
    rows: list[list[str | None]] | None = None,
    columns: list[NWayAnovaColumn] | None = None,
    kind: str = "multiple_variables",
) -> NWayAnovaInput:
    return NWayAnovaInput(
        table_id=5,
        table_name="Factor experiment",
        kind=kind,
        columns=columns if columns is not None else COLUMNS,
        rows=_balanced_rows() if rows is None else rows,
    )


def _params(
    requests: list[NWayAnovaComparisonRequest] | None = None,
    confidence_level: float = 0.95,
) -> NWayAnovaComparisonsParams:
    return NWayAnovaComparisonsParams(
        response_column=0,
        factor_columns=[1, 2, 3],
        requests=(
            requests if requests is not None else [NWayAnovaComparisonRequest(margin=[0], by=[])]
        ),
        confidence_level=confidence_level,
        weights="proportional",
        adjustment="holm",
    )


def _find(
    result,
    *,
    request_index: int,
    by: tuple[str, ...],
    a: tuple[str, ...],
    b: tuple[str, ...],
):
    for comparison in result.comparisons:
        if (
            comparison.request_index == request_index
            and tuple(comparison.by_levels) == by
            and tuple(comparison.margin_levels_a) == a
            and tuple(comparison.margin_levels_b) == b
        ):
            return comparison
    raise AssertionError("comparison not found")


def test_balanced_pairwise_matches_adjusted_mean_difference_and_plane_ci() -> None:
    params = _params(
        requests=[
            NWayAnovaComparisonRequest(margin=[0], by=[]),
            NWayAnovaComparisonRequest(margin=[0, 1], by=[]),
        ]
    )
    result = compute_n_way_anova_comparisons(_make_input(), params)
    assert result.params == params
    assert result.n_rows_used == 16
    assert result.n_rows_excluded == 0
    assert result.residual_df == 8.0
    assert result.residual_ms is not None and result.residual_ms > 0
    assert result.adjustment.method == "holm"
    assert result.adjustment.total_comparisons == 7
    assert result.adjustment.available_comparisons == 7
    assert result.adjustment.unavailable_comparisons == 0
    assert result.adjustment.family_count == 2
    assert result.adjustment.max_family_size == 6

    means = compute_n_way_anova_means(
        _make_input(),
        NWayAnovaMeansParams(
            response_column=0,
            factor_columns=[1, 2, 3],
            margins=[[0], [0, 1]],
            confidence_level=0.95,
            weights="proportional",
        ),
    )
    by_key = {(mean.margin_index, tuple(mean.levels)): mean for mean in means.means}
    comparison = _find(
        result,
        request_index=0,
        by=(),
        a=("a1",),
        b=("a2",),
    )
    assert comparison.available is True
    assert comparison.estimate == pytest.approx(
        (by_key[(0, ("a1",))].estimate or 0.0) - (by_key[(0, ("a2",))].estimate or 0.0),
        rel=1e-12,
        abs=1e-12,
    )
    assert comparison.standard_error == pytest.approx(
        math.sqrt(
            (by_key[(0, ("a1",))].standard_error or 0.0) ** 2
            + (by_key[(0, ("a2",))].standard_error or 0.0) ** 2
        ),
        rel=1e-12,
        abs=1e-12,
    )
    assert comparison.df == result.residual_df
    assert comparison.p_value is not None and 0 < comparison.p_value < 1
    assert comparison.p_value_adjusted is not None
    assert comparison.t_statistic == pytest.approx(
        (comparison.estimate or 0.0) / (comparison.standard_error or 1.0),
        rel=1e-12,
        abs=1e-12,
    )
    assert comparison.ci_lower is not None and comparison.ci_upper is not None
    assert math.isclose(
        (comparison.ci_lower + comparison.ci_upper) / 2.0,
        comparison.estimate or 0.0,
        rel_tol=1e-12,
        abs_tol=1e-12,
    )
    checks = {check.name: check for check in result.checks}
    assert checks["Complete observations"].status == "passed"
    assert checks["Residual degrees of freedom"].status == "passed"
    assert checks["Estimable comparisons"].status == "passed"
    assert checks["Multiple-comparison adjustment"].status == "passed"
    assert "Holm adjusted p-values" in result.summary
    assert "confidence intervals are plain 95% intervals" in result.summary
    json.dumps(result.model_dump(), allow_nan=False)


def test_holm_adjustment_is_within_each_by_group() -> None:
    rows = _balanced_rows(a_levels=("a1", "a2", "a3"))
    params = _params(
        requests=[
            NWayAnovaComparisonRequest(margin=[0], by=[1]),
            NWayAnovaComparisonRequest(margin=[0], by=[]),
        ]
    )
    result = compute_n_way_anova_comparisons(_make_input(rows), params)
    assert result.adjustment.family_count == 3
    assert result.adjustment.max_family_size == 3
    for by in (("b1",), ("b2",)):
        group = [
            comparison
            for comparison in result.comparisons
            if comparison.request_index == 0 and tuple(comparison.by_levels) == by
        ]
        assert len(group) == 3
        for comparison in group:
            assert comparison.available is True
            assert comparison.p_value is not None
            assert comparison.p_value_adjusted is not None
            assert comparison.p_value_adjusted >= comparison.p_value - 1e-15
        smallest = min(group, key=lambda comparison: comparison.p_value or 0.0)
        assert smallest.p_value_adjusted == pytest.approx(
            min(1.0, 3.0 * (smallest.p_value or 0.0)),
            rel=1e-12,
            abs=1e-12,
        )
    main_group = [comparison for comparison in result.comparisons if comparison.request_index == 1]
    assert len(main_group) == 3
    for comparison in main_group:
        assert comparison.p_value_adjusted is not None
        assert comparison.p_value_adjusted >= comparison.p_value - 1e-15


def test_simple_effect_pairwise_difference_matches_margin_means() -> None:
    rows = _balanced_rows(a_levels=("a1", "a2", "a3"))
    result = compute_n_way_anova_comparisons(
        _make_input(rows),
        _params(
            requests=[
                NWayAnovaComparisonRequest(margin=[0], by=[1]),
                NWayAnovaComparisonRequest(margin=[0], by=[1, 2]),
            ]
        ),
    )
    means = compute_n_way_anova_means(
        _make_input(rows),
        NWayAnovaMeansParams(
            response_column=0,
            factor_columns=[1, 2, 3],
            margins=[[0, 1], [0, 1, 2]],
            confidence_level=0.95,
            weights="proportional",
        ),
    )
    mean_by_key = {(mean.margin_index, tuple(mean.levels)): mean for mean in means.means}
    comparison = _find(
        result,
        request_index=0,
        by=("b2",),
        a=("a1",),
        b=("a3",),
    )
    mean_a = mean_by_key[(0, ("a1", "b2"))]
    mean_b = mean_by_key[(0, ("a3", "b2"))]
    assert comparison.estimate == pytest.approx(
        (mean_a.estimate or 0.0) - (mean_b.estimate or 0.0),
        rel=1e-12,
        abs=1e-12,
    )
    interaction = _find(
        result,
        request_index=1,
        by=("b1", "c2"),
        a=("a1",),
        b=("a2",),
    )
    mean_a = mean_by_key[(1, ("a1", "b1", "c2"))]
    mean_b = mean_by_key[(1, ("a2", "b1", "c2"))]
    assert interaction.estimate == pytest.approx(
        (mean_a.estimate or 0.0) - (mean_b.estimate or 0.0),
        rel=1e-12,
        abs=1e-12,
    )


def test_confidence_level_changes_interval_width_not_estimate() -> None:
    narrow = compute_n_way_anova_comparisons(
        _make_input(), _params(confidence_level=0.90)
    ).comparisons[0]
    wide = compute_n_way_anova_comparisons(
        _make_input(), _params(confidence_level=0.95)
    ).comparisons[0]
    assert narrow.estimate == wide.estimate
    assert narrow.standard_error == wide.standard_error
    narrow_width = (narrow.ci_upper or 0.0) - (narrow.ci_lower or 0.0)
    wide_width = (wide.ci_upper or 0.0) - (wide.ci_lower or 0.0)
    assert narrow_width < wide_width


def test_empty_cell_marks_comparisons_unavailable_and_excludes_them_from_holm() -> None:
    rows: list[list[str | None]] = []
    for a in ("a1", "a2"):
        for b in ("b1", "b2"):
            for c in ("c1", "c2"):
                if a == "a1" and b == "b1" and c == "c1":
                    continue
                for rep in range(2):
                    value = (
                        4.0 + 2.0 * (a == "a2") + 1.0 * (b == "b2") + 0.5 * (c == "c2") + 0.3 * rep
                    )
                    rows.append([f"{value:.12g}", a, b, c])
    result = compute_n_way_anova_comparisons(
        _make_input(rows),
        _params(
            requests=[
                NWayAnovaComparisonRequest(margin=[0], by=[]),
                NWayAnovaComparisonRequest(margin=[0, 1], by=[]),
            ]
        ),
    )
    main = result.comparisons[0]
    assert main.available is False
    assert main.estimate is None
    assert main.standard_error is None
    assert main.df is None
    assert main.t_statistic is None
    assert main.p_value is None
    assert main.p_value_adjusted is None
    assert main.ci_lower is None
    assert main.ci_upper is None
    assert main.note is not None and "empty" in main.note
    assert result.adjustment.unavailable_comparisons == 4
    assert result.adjustment.available_comparisons == 3
    interaction_group = [
        comparison for comparison in result.comparisons if comparison.request_index == 1
    ]
    available = [comparison for comparison in interaction_group if comparison.available]
    assert len(available) == 3
    smallest = min(available, key=lambda comparison: comparison.p_value or 0.0)
    for comparison in available:
        assert comparison.p_value is not None
        assert comparison.p_value_adjusted is not None
        assert comparison.p_value_adjusted >= comparison.p_value - 1e-15
    assert smallest.p_value_adjusted == pytest.approx(
        min(1.0, 3.0 * (smallest.p_value or 0.0)), rel=1e-12, abs=1e-12
    )
    checks = {check.name: check for check in result.checks}
    assert checks["Estimable comparisons"].status == "warning"
    assert "not estimable" in checks["Estimable comparisons"].detail.lower()
    assert "not estimable" in result.summary.lower()
    json.dumps(result.model_dump(), allow_nan=False)


def test_missing_rows_are_excluded_and_counted() -> None:
    rows = _balanced_rows()
    rows[0][0] = None
    rows[1][1] = "  "
    rows[2][2] = ""
    rows[3][0] = "not a number"
    result = compute_n_way_anova_comparisons(
        _make_input(rows),
        _params(requests=[NWayAnovaComparisonRequest(margin=[0], by=[])]),
    )
    assert result.n_rows_used == 12
    assert result.n_rows_excluded == 4
    checks = {check.name: check for check in result.checks}
    assert checks["Complete observations"].status == "warning"
    assert "4 row(s) excluded" in checks["Complete observations"].detail


def test_zero_residual_df_marks_comparisons_unavailable() -> None:
    rows = [
        ["1", "a1", "b1", "c1"],
        ["2", "a1", "b2", "c1"],
        ["3", "a2", "b1", "c1"],
        ["4", "a2", "b2", "c1"],
    ]
    columns = [
        NWayAnovaColumn(title="Y", role="value"),
        NWayAnovaColumn(title="A", role="value"),
        NWayAnovaColumn(title="B", role="value"),
        NWayAnovaColumn(title="C", role="value"),
    ]
    result = compute_n_way_anova_comparisons(
        _make_input(rows, columns),
        NWayAnovaComparisonsParams(
            response_column=0,
            factor_columns=[1, 2],
            requests=[NWayAnovaComparisonRequest(margin=[0], by=[])],
            confidence_level=0.95,
            weights="proportional",
            adjustment="holm",
        ),
    )
    assert result.residual_df == 0.0
    assert result.residual_ms is None
    assert all(comparison.available is False for comparison in result.comparisons)
    assert all(comparison.estimate is None for comparison in result.comparisons)
    assert all(comparison.p_value_adjusted is None for comparison in result.comparisons)
    assert all(
        comparison.note is not None and "residual degrees of freedom" in comparison.note
        for comparison in result.comparisons
    )
    checks = {check.name: check for check in result.checks}
    assert checks["Residual degrees of freedom"].status == "failed"


def test_large_values_stay_finite_and_json_safe() -> None:
    rows = _balanced_rows()
    scaled = [
        [f"{float(row[0]) * 1e120:.12g}", row[1], row[2], row[3]]  # type: ignore[arg-type]
        for row in rows
    ]
    result = compute_n_way_anova_comparisons(
        _make_input(scaled),
        _params(requests=[NWayAnovaComparisonRequest(margin=[0], by=[])]),
    )
    for comparison in result.comparisons:
        assert comparison.available is True
        assert comparison.estimate is not None and math.isfinite(comparison.estimate)
        assert comparison.standard_error is not None
        assert math.isfinite(comparison.standard_error)
        assert comparison.ci_lower is not None and math.isfinite(comparison.ci_lower)
        assert comparison.ci_upper is not None and math.isfinite(comparison.ci_upper)
    json.dumps(result.model_dump(), allow_nan=False)


def test_rejects_too_many_design_columns_with_clear_error() -> None:
    level_count = math.isqrt(MAX_DESIGN_COLUMNS) + 1
    rows = [[str(index + 1), f"a{index}", f"b{index}"] for index in range(level_count)]
    columns = [
        NWayAnovaColumn(title="Y", role="value"),
        NWayAnovaColumn(title="A", role="value"),
        NWayAnovaColumn(title="B", role="value"),
    ]
    expected_columns = level_count * level_count
    params = NWayAnovaComparisonsParams(
        response_column=0,
        factor_columns=[1, 2],
        requests=[NWayAnovaComparisonRequest(margin=[0], by=[])],
        confidence_level=0.95,
        weights="proportional",
        adjustment="holm",
    )
    with pytest.raises(
        NWayAnovaInputError,
        match=(f"{expected_columns} design columns, over the limit of {MAX_DESIGN_COLUMNS}"),
    ):
        compute_n_way_anova_comparisons(_make_input(rows, columns), params)


def test_rejects_too_many_comparisons_with_clear_error() -> None:
    levels = max(2, math.isqrt(2 * MAX_COMPARISONS) + 2)
    a_levels = tuple(f"a{index}" for index in range(levels))
    rows = _balanced_rows(a_levels=a_levels, b_levels=("b1", "b2"), c_levels=("c1",))
    columns = COLUMNS
    params = NWayAnovaComparisonsParams(
        response_column=0,
        factor_columns=[1, 2],
        requests=[NWayAnovaComparisonRequest(margin=[0], by=[])],
        confidence_level=0.95,
        weights="proportional",
        adjustment="holm",
    )
    with pytest.raises(NWayAnovaInputError, match="comparisons, over the limit"):
        compute_n_way_anova_comparisons(_make_input(rows, columns), params)


def test_rejects_invalid_inputs_and_requests() -> None:
    with pytest.raises(NWayAnovaInputError, match="Multiple variables"):
        compute_n_way_anova_comparisons(_make_input(kind="grouped"), _params())
    with pytest.raises(NWayAnovaInputError, match="Multiple variables"):
        compute_n_way_anova_comparisons(
            _make_input(kind="grouped", rows=[["1", "a1", "b1", "c1"]]),
            _params(),
        )
    with pytest.raises(NWayAnovaInputError, match="cannot repeat"):
        compute_n_way_anova_comparisons(
            _make_input(),
            NWayAnovaComparisonsParams(
                response_column=0,
                factor_columns=[1, 1, 2],
                requests=[NWayAnovaComparisonRequest(margin=[0], by=[])],
                confidence_level=0.95,
                weights="proportional",
                adjustment="holm",
            ),
        )
    with pytest.raises(NWayAnovaInputError, match="cannot also be a factor"):
        compute_n_way_anova_comparisons(
            _make_input(),
            NWayAnovaComparisonsParams(
                response_column=0,
                factor_columns=[0, 1, 2],
                requests=[NWayAnovaComparisonRequest(margin=[0], by=[])],
                confidence_level=0.95,
                weights="proportional",
                adjustment="holm",
            ),
        )
    with pytest.raises(ValidationError):
        NWayAnovaComparisonsParams(
            response_column=0,
            factor_columns=[1, 2, 3],
            requests=[],
            confidence_level=0.95,
            weights="proportional",
            adjustment="holm",
        )
    with pytest.raises(ValidationError):
        NWayAnovaComparisonRequest(margin=[], by=[])
    with pytest.raises(NWayAnovaInputError, match="outside the selected factors"):
        compute_n_way_anova_comparisons(
            _make_input(),
            _params(requests=[NWayAnovaComparisonRequest(margin=[3], by=[])]),
        )
    with pytest.raises(NWayAnovaInputError, match="increasing order without repeats"):
        compute_n_way_anova_comparisons(
            _make_input(),
            _params(requests=[NWayAnovaComparisonRequest(margin=[1, 0], by=[])]),
        )
    with pytest.raises(NWayAnovaInputError, match="By factor indices must be in increasing"):
        compute_n_way_anova_comparisons(
            _make_input(),
            _params(requests=[NWayAnovaComparisonRequest(margin=[0], by=[2, 1])]),
        )
    with pytest.raises(NWayAnovaInputError, match="cannot overlap"):
        compute_n_way_anova_comparisons(
            _make_input(),
            _params(requests=[NWayAnovaComparisonRequest(margin=[0], by=[0])]),
        )
    with pytest.raises(NWayAnovaInputError, match="requests cannot repeat"):
        compute_n_way_anova_comparisons(
            _make_input(),
            _params(
                requests=[
                    NWayAnovaComparisonRequest(margin=[0], by=[1]),
                    NWayAnovaComparisonRequest(margin=[0], by=[1]),
                ]
            ),
        )
    with pytest.raises(ValidationError):
        NWayAnovaComparisonsParams(
            response_column=0,
            factor_columns=[1, 2, 3],
            requests=[NWayAnovaComparisonRequest(margin=[0], by=[])],
            confidence_level=0.95,
            weights="equal",  # type: ignore[arg-type]
            adjustment="holm",
        )
    with pytest.raises(ValidationError):
        NWayAnovaComparisonsParams(
            response_column=0,
            factor_columns=[1, 2, 3],
            requests=[NWayAnovaComparisonRequest(margin=[0], by=[])],
            confidence_level=1.0,
            weights="proportional",
            adjustment="holm",
        )
    with pytest.raises(ValidationError):
        NWayAnovaComparisonsParams(
            response_column=0,
            factor_columns=[1, 2, 3],
            requests=[NWayAnovaComparisonRequest(margin=[0], by=[])],
            confidence_level=0.95,
            weights="proportional",
            adjustment="bonferroni",  # type: ignore[arg-type]
        )
