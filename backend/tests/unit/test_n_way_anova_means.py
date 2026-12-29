from __future__ import annotations

import json
import math

import pytest
from pydantic import ValidationError

from app.stats.n_way_anova import (
    NWayAnovaColumn,
    NWayAnovaInput,
    NWayAnovaInputError,
    NWayAnovaParams,
    compute_n_way_anova,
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


def _balanced_rows() -> list[list[str | None]]:
    rows: list[list[str | None]] = []
    index = 0
    for a in ("a1", "a2"):
        for b in ("b1", "b2"):
            for c in ("c1", "c2"):
                for rep in range(2):
                    value = (
                        10.0
                        + (4.5 if a == "a2" else 0.0)
                        + (3.0 if b == "b2" else 0.0)
                        + (2.0 if c == "c2" else 0.0)
                        + (1.1 if a == "a2" and b == "b2" and c == "c2" else 0.0)
                        + (rep - 0.5) * (0.9 + 0.1 * index)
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
    response_column: int = 0,
    factor_columns: list[int] | None = None,
    margins: list[list[int]] | None = None,
    confidence_level: float = 0.95,
) -> NWayAnovaMeansParams:
    return NWayAnovaMeansParams(
        response_column=response_column,
        factor_columns=factor_columns if factor_columns is not None else [1, 2, 3],
        margins=margins if margins is not None else [[0]],
        confidence_level=confidence_level,
        weights="proportional",
    )


def _unbalanced_rows() -> list[list[str | None]]:
    rows: list[list[str | None]] = []
    counts = [3, 3, 2, 2, 2, 2, 1, 1]
    cell = 0
    for a in ("a1", "a2"):
        for b in ("b1", "b2"):
            for c in ("c1", "c2"):
                for rep in range(counts[cell]):
                    value = 5.0 + 2.0 * (a == "a2") + 1.5 * (b == "b2") + 0.8 * (c == "c2")
                    value += 1.2 * (a == "a2" and b == "b2") + 0.4 * rep + 0.07 * cell
                    rows.append([f"{value:.12g}", a, b, c])
                cell += 1
    return rows


def test_balanced_means_report_ci_and_echo_params() -> None:
    params = _params(margins=[[0], [0, 1]])
    result = compute_n_way_anova_means(_make_input(), params)
    assert result.params == params
    assert result.n_rows_used == 16
    assert result.n_rows_excluded == 0
    assert result.residual_df == 8.0
    assert result.residual_ms is not None and result.residual_ms > 0
    assert len(result.means) == 6
    assert [mean.source for mean in result.means] == [
        "A",
        "A",
        "A x B",
        "A x B",
        "A x B",
        "A x B",
    ]
    for mean in result.means:
        assert mean.available is True
        assert mean.note is None
        assert mean.estimate is not None
        assert mean.standard_error is not None and mean.standard_error > 0
        assert mean.df == result.residual_df
        assert mean.ci_lower is not None and mean.ci_lower < mean.estimate
        assert mean.ci_upper is not None and mean.estimate < mean.ci_upper
        assert math.isclose(
            (mean.ci_lower + mean.ci_upper) / 2.0,
            mean.estimate,
            rel_tol=1e-12,
            abs_tol=1e-12,
        )
    checks = {check.name: check for check in result.checks}
    assert checks["Complete observations"].status == "passed"
    assert checks["Residual degrees of freedom"].status == "passed"
    assert checks["Estimable adjusted means"].status == "passed"
    assert "proportional weights" in result.summary
    assert "95% confidence intervals" in result.summary
    json.dumps(result.model_dump(), allow_nan=False)


def test_unbalanced_means_use_proportional_weights_not_raw_marginal_means() -> None:
    rows = _unbalanced_rows()
    params = _params(margins=[[0]])
    means = compute_n_way_anova_means(_make_input(rows), params)
    nway = compute_n_way_anova(
        _make_input(rows),
        NWayAnovaParams(response_column=0, factor_columns=[1, 2, 3], alpha=0.05),
    )
    a1 = means.means[0]
    assert a1.available is True
    assert a1.estimate is not None
    complement_counts: dict[tuple[str, str], int] = {}
    cells: dict[tuple[str, str, str], list[float]] = {}
    for row in rows:
        a, b, c = str(row[1]), str(row[2]), str(row[3])
        complement_counts[(b, c)] = complement_counts.get((b, c), 0) + 1
        cells.setdefault((a, b, c), []).append(float(row[0] or 0.0))
    expected = sum(
        complement_counts[(b, c)] / len(rows) * (sum(values) / len(values))
        for (a, b, c), values in cells.items()
        if a == "a1"
    )
    assert a1.estimate == pytest.approx(expected, rel=1e-12, abs=1e-12)
    raw_a1 = nway.factors[0].means[0]
    assert raw_a1 is not None and abs(a1.estimate - raw_a1) > 1e-6


def test_confidence_level_changes_interval_width() -> None:
    narrow = compute_n_way_anova_means(_make_input(), _params(confidence_level=0.90))
    wide = compute_n_way_anova_means(_make_input(), _params(confidence_level=0.95))
    narrow_mean = narrow.means[0]
    wide_mean = wide.means[0]
    assert narrow_mean.estimate == wide_mean.estimate
    assert narrow_mean.standard_error == wide_mean.standard_error
    narrow_width = (narrow_mean.ci_upper or 0.0) - (narrow_mean.ci_lower or 0.0)
    wide_width = (wide_mean.ci_upper or 0.0) - (wide_mean.ci_lower or 0.0)
    assert narrow_width < wide_width


def test_empty_cell_marks_non_estimable_means_unavailable() -> None:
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
    result = compute_n_way_anova_means(
        _make_input(rows),
        _params(margins=[[0], [0, 1], [0, 1, 2]]),
    )
    by_key = {(mean.margin_index, tuple(mean.levels)): mean for mean in result.means}
    a1 = by_key[(0, ("a1",))]
    a2 = by_key[(0, ("a2",))]
    missing_cell = by_key[(2, ("a1", "b1", "c1"))]
    other_cell = by_key[(2, ("a2", "b1", "c1"))]
    assert a1.available is False
    assert a1.estimate is None
    assert a1.standard_error is None
    assert a1.df is None
    assert a1.ci_lower is None
    assert a1.ci_upper is None
    assert a1.note is not None and "empty" in a1.note
    assert "a1" in a1.note and "b1" in a1.note and "c1" in a1.note
    assert a2.available is True
    assert missing_cell.available is False
    assert missing_cell.note is not None and "empty" in missing_cell.note
    assert other_cell.available is True
    checks = {check.name: check for check in result.checks}
    assert checks["Estimable adjusted means"].status == "warning"
    assert "not estimable" in checks["Estimable adjusted means"].detail.lower()
    assert "not estimable" in result.summary.lower()
    json.dumps(result.model_dump(), allow_nan=False)


def test_missing_rows_are_excluded_and_counted() -> None:
    rows = _balanced_rows()
    rows[0][0] = None
    rows[1][1] = "  "
    rows[2][2] = ""
    rows[3][0] = "not a number"
    result = compute_n_way_anova_means(_make_input(rows), _params(margins=[[0], [1]]))
    assert result.n_rows_used == 12
    assert result.n_rows_excluded == 4
    checks = {check.name: check for check in result.checks}
    assert checks["Complete observations"].status == "warning"
    assert "4 row(s) excluded" in checks["Complete observations"].detail


def test_zero_residual_df_marks_means_unavailable() -> None:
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
    result = compute_n_way_anova_means(
        _make_input(rows, columns),
        _params(factor_columns=[1, 2], margins=[[0], [0, 1]]),
    )
    assert result.residual_df == 0.0
    assert result.residual_ms is None
    assert all(mean.available is False for mean in result.means)
    assert all(mean.estimate is None for mean in result.means)
    assert all(
        mean.note is not None and "residual degrees of freedom" in mean.note
        for mean in result.means
    )
    checks = {check.name: check for check in result.checks}
    assert checks["Residual degrees of freedom"].status == "failed"


def test_five_factors_are_supported() -> None:
    rows: list[list[str | None]] = []
    for index in range(64):
        factors = ["a1" if (index >> bit) & 1 == 0 else "a2" for bit in range(5)]
        value = 10.0 + sum(
            (position + 1) * (1 if factors[position] == "a2" else 0) for position in range(5)
        )
        value += 0.01 * index
        rows.append([f"{value:.12g}", *factors])
    columns = [NWayAnovaColumn(title="Y", role="value")] + [
        NWayAnovaColumn(title=f"F{position + 1}", role="value") for position in range(5)
    ]
    result = compute_n_way_anova_means(
        _make_input(rows, columns),
        _params(factor_columns=[1, 2, 3, 4, 5], margins=[[0], [0, 4]]),
    )
    assert len(result.factors) == 5
    assert len(result.means) == 6
    assert all(mean.available for mean in result.means)


def test_large_values_stay_finite_and_json_safe() -> None:
    rows = _balanced_rows()
    scaled = [
        [f"{float(row[0]) * 1e120:.12g}", row[1], row[2], row[3]]  # type: ignore[arg-type]
        for row in rows
    ]
    result = compute_n_way_anova_means(
        _make_input(scaled),
        _params(margins=[[0], [0, 1]]),
    )
    for mean in result.means:
        assert mean.available is True
        assert mean.estimate is not None and math.isfinite(mean.estimate)
        assert mean.standard_error is not None and math.isfinite(mean.standard_error)
        assert mean.ci_lower is not None and math.isfinite(mean.ci_lower)
        assert mean.ci_upper is not None and math.isfinite(mean.ci_upper)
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
    with pytest.raises(
        NWayAnovaInputError,
        match=(f"{expected_columns} design columns, over the limit of {MAX_DESIGN_COLUMNS}"),
    ):
        compute_n_way_anova_means(
            _make_input(rows, columns),
            _params(factor_columns=[1, 2], margins=[[0]]),
        )


def test_rejects_invalid_inputs_and_margins() -> None:
    with pytest.raises(NWayAnovaInputError, match="Multiple variables"):
        compute_n_way_anova_means(_make_input(kind="grouped"), _params())
    with pytest.raises(NWayAnovaInputError, match="Multiple variables"):
        compute_n_way_anova_means(
            _make_input(kind="grouped", rows=[["1", "a1", "b1", "c1"]]),
            _params(),
        )
    with pytest.raises(NWayAnovaInputError, match="cannot repeat"):
        compute_n_way_anova_means(_make_input(), _params(factor_columns=[1, 1, 2]))
    with pytest.raises(NWayAnovaInputError, match="cannot also be a factor"):
        compute_n_way_anova_means(_make_input(), _params(factor_columns=[0, 1, 2]))

    with pytest.raises(ValidationError):
        NWayAnovaMeansParams(
            response_column=0,
            factor_columns=[1, 2, 3],
            margins=[],
            confidence_level=0.95,
            weights="proportional",
        )
    with pytest.raises(NWayAnovaInputError, match="at least one factor"):
        compute_n_way_anova_means(_make_input(), _params(margins=[[]]))
    with pytest.raises(NWayAnovaInputError, match="outside the selected factors"):
        compute_n_way_anova_means(_make_input(), _params(margins=[[0, 3]]))
    with pytest.raises(NWayAnovaInputError, match="increasing order without repeats"):
        compute_n_way_anova_means(_make_input(), _params(margins=[[1, 1]]))
    with pytest.raises(NWayAnovaInputError, match="increasing order without repeats"):
        compute_n_way_anova_means(_make_input(), _params(margins=[[1, 0]]))
    with pytest.raises(NWayAnovaInputError, match="Margins cannot repeat"):
        compute_n_way_anova_means(_make_input(), _params(margins=[[0], [0]]))
    with pytest.raises(ValidationError):
        NWayAnovaMeansParams(
            response_column=0,
            factor_columns=[1, 2, 3],
            margins=[[0]],
            confidence_level=0.95,
            weights="equal",  # type: ignore[arg-type]
        )
    with pytest.raises(ValidationError):
        NWayAnovaMeansParams(
            response_column=0,
            factor_columns=[1, 2, 3],
            margins=[[0]],
            confidence_level=1.0,
            weights="proportional",
        )
