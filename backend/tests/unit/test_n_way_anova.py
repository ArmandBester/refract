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
    alpha: float = 0.05,
) -> NWayAnovaParams:
    return NWayAnovaParams(
        response_column=response_column,
        factor_columns=factor_columns if factor_columns is not None else [1, 2, 3],
        alpha=alpha,
    )


def test_balanced_three_way_effects_and_invariants() -> None:
    result = compute_n_way_anova(_make_input(), _params())
    assert result.n_rows_used == 16
    assert result.n_rows_excluded == 0
    assert result.response_title == "Y"
    assert [factor.column for factor in result.factors] == ["A", "B", "C"]
    assert [factor.levels for factor in result.factors] == [
        ["a1", "a2"],
        ["b1", "b2"],
        ["c1", "c2"],
    ]
    assert [effect.source for effect in result.effects] == [
        "A",
        "B",
        "C",
        "A x B",
        "A x C",
        "B x C",
        "A x B x C",
        "Residual",
        "Total",
    ]
    assert [effect.factor_indices for effect in result.effects[:7]] == [
        [0],
        [1],
        [2],
        [0, 1],
        [0, 2],
        [1, 2],
        [0, 1, 2],
    ]
    main_effects = result.effects[:7]
    assert all(effect.df == 1.0 for effect in main_effects)
    assert all(
        effect.statistic is not None
        and math.isfinite(effect.statistic)
        and effect.p_value is not None
        and 0.0 <= effect.p_value <= 1.0
        and effect.partial_eta_squared is not None
        and 0.0 <= effect.partial_eta_squared <= 1.0
        for effect in main_effects
    )
    residual = next(effect for effect in result.effects if effect.source == "Residual")
    total = next(effect for effect in result.effects if effect.source == "Total")
    assert residual.df == 8.0
    assert total.df == 15.0
    assert sum(effect.df or 0.0 for effect in main_effects) + (residual.df or 0.0) == 15.0
    assert len(result.cell_summaries) == 8
    assert all(cell.n == 2 for cell in result.cell_summaries)
    checks = {check.name: check for check in result.checks}
    assert checks["Complete observations"].status == "passed"
    assert checks["Factor levels"].status == "passed"
    assert checks["Residual degrees of freedom"].status == "passed"
    assert "3-way ANOVA" in result.summary
    assert "A x B x C" in result.summary
    json.dumps(result.model_dump(), allow_nan=False)


def test_factor_order_changes_type_i_sums_of_squares_on_unbalanced_data() -> None:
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
    abc = compute_n_way_anova(_make_input(rows), _params(factor_columns=[1, 2, 3]))
    cab = compute_n_way_anova(_make_input(rows), _params(factor_columns=[3, 1, 2]))
    assert abc.effects[0].source == "A"
    assert cab.effects[0].source == "C"
    assert abc.effects[0].ss != cab.effects[0].ss
    residual_abc = next(effect for effect in abc.effects if effect.source == "Residual")
    residual_cab = next(effect for effect in cab.effects if effect.source == "Residual")
    assert residual_abc.ss == pytest.approx(residual_cab.ss or 0.0, rel=1e-12, abs=1e-12)
    assert residual_abc.df == residual_cab.df


def test_drops_rows_with_missing_or_non_numeric_values() -> None:
    rows = _balanced_rows()
    rows[1][0] = None
    rows[2][0] = "not a number"
    rows[3][1] = "  "
    rows[4][2] = ""
    result = compute_n_way_anova(_make_input(rows), _params())
    assert result.n_rows_used == 12
    assert result.n_rows_excluded == 4
    checks = {check.name: check for check in result.checks}
    assert checks["Complete observations"].status == "warning"
    assert "4 row(s) excluded" in checks["Complete observations"].detail
    assert "4 row(s)" in result.summary or "12" in result.summary
    json.dumps(result.model_dump(), allow_nan=False)


def test_trimmed_factor_values_form_levels_in_first_appearance_order() -> None:
    rows = [
        ["1", " b ", "x"],
        ["2", "a", "y"],
        ["3", "b", "x"],
        ["4", "a", "y"],
        ["5", "b", "y"],
        ["6", "a", "x"],
    ]
    columns = [
        NWayAnovaColumn(title="Y", role="value"),
        NWayAnovaColumn(title="A", role="value"),
        NWayAnovaColumn(title="B", role="value"),
    ]
    result = compute_n_way_anova(
        _make_input(rows, columns),
        _params(factor_columns=[1, 2]),
    )
    assert result.factors[0].levels == ["b", "a"]
    assert result.factors[1].levels == ["x", "y"]


def test_empty_cell_reports_zero_df_interaction_without_failing() -> None:
    rows: list[list[str | None]] = []
    for a in ("a1", "a2"):
        for b in ("b1", "b2"):
            if a == "a2" and b == "b2":
                continue
            for rep in range(3):
                value = 4.0 + 2.0 * (a == "a2") + 1.0 * (b == "b2") + 0.3 * rep
                rows.append([f"{value:.12g}", a, b, "unused"])
    columns = [
        NWayAnovaColumn(title="Y", role="value"),
        NWayAnovaColumn(title="A", role="value"),
        NWayAnovaColumn(title="B", role="value"),
        NWayAnovaColumn(title="Unused", role="value"),
    ]
    result = compute_n_way_anova(
        _make_input(rows, columns),
        _params(factor_columns=[1, 2]),
    )
    interaction = next(effect for effect in result.effects if effect.source == "A x B")
    assert interaction.df == 0.0
    assert interaction.statistic is None
    assert interaction.p_value is None
    residual = next(effect for effect in result.effects if effect.source == "Residual")
    assert residual.df is not None and residual.df > 0
    checks = {check.name: check for check in result.checks}
    assert checks["Residual degrees of freedom"].status == "passed"
    json.dumps(result.model_dump(), allow_nan=False)


def test_five_factors_are_supported_with_all_interactions() -> None:
    rows: list[list[str | None]] = []
    for index in range(32):
        factors = ["a1" if (index >> bit) & 1 == 0 else "a2" for bit in range(5)]
        value = 10.0 + sum(
            (position + 1) * (1 if factors[position] == "a2" else 0) for position in range(5)
        )
        value += 0.01 * index
        rows.append([f"{value:.12g}", *factors])
    columns = [NWayAnovaColumn(title="Y", role="value")] + [
        NWayAnovaColumn(title=f"F{position + 1}", role="value") for position in range(5)
    ]
    result = compute_n_way_anova(
        _make_input(rows, columns),
        _params(factor_columns=[1, 2, 3, 4, 5]),
    )
    assert len(result.factors) == 5
    assert len(result.effects) == 33
    assert result.effects[-2].source == "Residual"
    assert result.effects[-1].source == "Total"


def test_large_values_stay_finite_and_json_safe() -> None:
    rows = _balanced_rows()
    scaled = [
        [f"{float(row[0]) * 1e120:.12g}", row[1], row[2], row[3]]  # type: ignore[arg-type]
        for row in rows
    ]
    result = compute_n_way_anova(_make_input(scaled), _params())
    for effect in result.effects:
        if effect.statistic is not None:
            assert math.isfinite(effect.statistic)
        if effect.p_value is not None:
            assert 0.0 <= effect.p_value <= 1.0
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
    assert expected_columns > MAX_DESIGN_COLUMNS
    with pytest.raises(
        NWayAnovaInputError,
        match=(f"{expected_columns} design columns, over the limit of {MAX_DESIGN_COLUMNS}"),
    ):
        compute_n_way_anova(
            _make_input(rows, columns),
            _params(factor_columns=[1, 2]),
        )


def test_rejects_invalid_inputs() -> None:
    with pytest.raises(NWayAnovaInputError, match="Multiple variables"):
        compute_n_way_anova(_make_input(kind="grouped"), _params())
    with pytest.raises(NWayAnovaInputError, match="no columns"):
        compute_n_way_anova(
            _make_input(columns=[]),
            _params(factor_columns=[1, 2]),
        )
    with pytest.raises(NWayAnovaInputError, match="Response column index"):
        compute_n_way_anova(_make_input(), _params(response_column=9))
    with pytest.raises(NWayAnovaInputError, match="Factor column index"):
        compute_n_way_anova(_make_input(), _params(factor_columns=[1, 9]))
    with pytest.raises(NWayAnovaInputError, match="cannot repeat"):
        compute_n_way_anova(_make_input(), _params(factor_columns=[1, 1]))
    with pytest.raises(NWayAnovaInputError, match="cannot also be a factor"):
        compute_n_way_anova(_make_input(), _params(factor_columns=[0, 1, 2]))
    with pytest.raises(NWayAnovaInputError, match="No rows have a numeric response"):
        compute_n_way_anova(
            _make_input([["", "a1", "b1", "c1"]]),
            _params(),
        )
    constant_factor = _make_input([[row[0], "same", row[2], row[3]] for row in _balanced_rows()])
    with pytest.raises(NWayAnovaInputError, match="Factor 'A' must have at least two levels"):
        compute_n_way_anova(constant_factor, _params())
    with pytest.raises(ValidationError):
        NWayAnovaParams(response_column=0, factor_columns=[1])
    with pytest.raises(ValidationError):
        NWayAnovaParams(response_column=0, factor_columns=[1, 2, 3, 4, 5, 6])
