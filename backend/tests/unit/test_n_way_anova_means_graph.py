from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from app.graphs.brackets import stars_for_p_value
from app.graphs.models import GraphInputError
from app.graphs.n_way_anova_means import compute_n_way_anova_means_graph
from app.graphs.n_way_anova_means_models import (
    NWayAnovaMeansGraphParams,
    NWayAnovaMeansGraphStyle,
)
from app.stats.n_way_anova import NWayAnovaColumn, NWayAnovaInput
from app.stats.n_way_anova_comparisons import (
    NWayAnovaComparisonRequest,
    NWayAnovaComparisonsParams,
    compute_n_way_anova_comparisons,
)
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


def _balanced_rows(*, equal_a: bool = False) -> list[list[str | None]]:
    rows: list[list[str | None]] = []
    for a in ("a1", "a2"):
        for b in ("b1", "b2"):
            for c in ("c1", "c2"):
                for rep in range(4):
                    a_effect = 0.0 if equal_a else (6.0 if a == "a2" else 0.0)
                    value = (
                        10.0
                        + a_effect
                        + (2.0 if b == "b2" else 0.0)
                        + (1.0 if c == "c2" else 0.0)
                        + (rep - 1.5) * 0.25
                    )
                    rows.append([f"{value:.12g}", a, b, c])
    return rows


def _make_input(rows: list[list[str | None]] | None = None) -> NWayAnovaInput:
    return NWayAnovaInput(
        table_id=7,
        table_name="Factor experiment",
        kind="multiple_variables",
        columns=COLUMNS,
        rows=_balanced_rows() if rows is None else rows,
    )


def _means(
    rows: list[list[str | None]] | None = None,
    *,
    margin: list[int] | None = None,
    confidence_level: float = 0.95,
):
    params = NWayAnovaMeansParams(
        response_column=0,
        factor_columns=[1, 2, 3],
        margins=[margin if margin is not None else [0]],
        confidence_level=confidence_level,
        weights="proportional",
    )
    return compute_n_way_anova_means(_make_input(rows), params)


def _comparisons(
    rows: list[list[str | None]] | None,
    margin: list[int],
    *,
    by: list[int] | None = None,
):
    params = NWayAnovaComparisonsParams(
        response_column=0,
        factor_columns=[1, 2, 3],
        requests=[NWayAnovaComparisonRequest(margin=margin, by=by if by is not None else [])],
        confidence_level=0.95,
        weights="proportional",
        adjustment="holm",
    )
    return compute_n_way_anova_comparisons(_make_input(rows), params)


def test_adjusted_mean_graph_draws_estimates_and_confidence_intervals() -> None:
    analysis = _means()
    params = NWayAnovaMeansGraphParams(analysis=analysis.params)
    result = compute_n_way_anova_means_graph(analysis, params)
    assert result.params == params
    assert result.response_title == "Y"
    assert result.margin_source == "A"
    assert result.categories == ["a1", "a2"]
    assert result.brackets == []
    assert result.notes == []
    assert len(result.figure.data) == 1
    trace = result.figure.data[0]
    assert trace["mode"] == "markers"
    assert trace["showlegend"] is False
    assert trace["x"] == [0.0, 1.0]
    estimates = [mean.estimate for mean in analysis.means]
    assert trace["y"] == pytest.approx(estimates)
    assert trace["error_y"]["symmetric"] is False
    assert trace["error_y"]["array"] == pytest.approx(
        [mean.ci_upper - mean.estimate for mean in analysis.means]
    )
    assert trace["error_y"]["arrayminus"] == pytest.approx(
        [mean.estimate - mean.ci_lower for mean in analysis.means]
    )
    assert trace["error_y"]["color"] == "#2f6f9f"
    assert trace["marker"] == {"color": "#2f6f9f", "symbol": "circle", "size": 9.0}
    assert "95% CI" in trace["hovertemplate"]
    layout = result.figure.layout
    assert layout["xaxis"]["title"]["text"] == "Levels"
    assert layout["yaxis"]["title"]["text"] == "Adjusted mean"
    assert layout["xaxis"]["ticktext"] == ["a1", "a2"]
    assert "shapes" not in layout
    assert "annotations" not in layout
    json.dumps(result.model_dump(), allow_nan=False)


def test_adjusted_mean_graph_adds_holm_comparison_brackets_and_filters_alpha() -> None:
    rows = _balanced_rows()
    analysis = _means(rows)
    comparisons = _comparisons(rows, [0])
    params = NWayAnovaMeansGraphParams(
        analysis=analysis.params,
        show_comparison_brackets=True,
        only_significant_brackets=False,
    )
    result = compute_n_way_anova_means_graph(analysis, params, comparisons=comparisons)
    comparison = comparisons.comparisons[0]
    assert comparison.p_value_adjusted is not None
    assert len(result.brackets) == 1
    bracket = result.brackets[0]
    assert (bracket.group_a_index, bracket.group_b_index) == (0, 1)
    assert bracket.p_value == pytest.approx(comparison.p_value_adjusted)
    assert bracket.label == stars_for_p_value(comparison.p_value_adjusted, 0.05)
    layout = result.figure.layout
    assert len(layout["shapes"]) == 3
    assert len(layout["annotations"]) == 1
    assert layout["annotations"][0]["text"] == bracket.label
    assert layout["yaxis"]["range"][1] > max(mean.ci_upper for mean in analysis.means)

    equal_rows = _balanced_rows(equal_a=True)
    equal_analysis = _means(equal_rows)
    equal_comparisons = _comparisons(equal_rows, [0])
    filtered = compute_n_way_anova_means_graph(
        equal_analysis,
        NWayAnovaMeansGraphParams(
            analysis=equal_analysis.params,
            show_comparison_brackets=True,
            only_significant_brackets=True,
            alpha=0.05,
        ),
        comparisons=equal_comparisons,
    )
    assert filtered.brackets == []
    assert "shapes" not in filtered.figure.layout
    assert any("No Holm-adjusted comparison met alpha" in note for note in filtered.notes)

    with pytest.raises(GraphInputError, match="comparison analysis result"):
        compute_n_way_anova_means_graph(analysis, params)


def test_adjusted_mean_graph_bracket_indices_follow_mean_order_for_interactions() -> None:
    rows = _balanced_rows()
    analysis = _means(rows, margin=[0, 1])
    comparisons = _comparisons(rows, [0, 1])
    result = compute_n_way_anova_means_graph(
        analysis,
        NWayAnovaMeansGraphParams(
            analysis=analysis.params,
            show_comparison_brackets=True,
            only_significant_brackets=False,
        ),
        comparisons=comparisons,
    )
    assert result.categories == ["a1 / b1", "a1 / b2", "a2 / b1", "a2 / b2"]
    positions = {tuple(mean.level_indices): index for index, mean in enumerate(analysis.means)}
    assert len(result.brackets) == len(comparisons.comparisons)
    for comparison in comparisons.comparisons:
        first = positions[tuple(comparison.margin_level_indices_a)]
        second = positions[tuple(comparison.margin_level_indices_b)]
        expected_label = stars_for_p_value(float(comparison.p_value_adjusted or 0.0), 0.05)
        matches = [
            bracket
            for bracket in result.brackets
            if bracket.group_a_index == first and bracket.group_b_index == second
        ]
        assert len(matches) == 1
        assert matches[0].label == expected_label


def test_adjusted_mean_graph_draws_simple_effect_brackets_within_by_groups() -> None:
    rows: list[list[str | None]] = []
    for a in ("a1", "a2"):
        for b in ("b1", "b2"):
            for c in ("c1", "c2"):
                for rep in range(4):
                    a_effect = 0.2 if b == "b1" else 8.0
                    value = (
                        10.0
                        + (a_effect if a == "a2" else 0.0)
                        + (2.0 if b == "b2" else 0.0)
                        + (1.0 if c == "c2" else 0.0)
                        + (rep - 1.5) * 0.25
                    )
                    rows.append([f"{value:.12g}", a, b, c])
    analysis = _means(rows, margin=[0, 1])
    comparisons = _comparisons(rows, [0], by=[1])
    result = compute_n_way_anova_means_graph(
        analysis,
        NWayAnovaMeansGraphParams(
            analysis=analysis.params,
            show_comparison_brackets=True,
            bracket_by=[1],
            only_significant_brackets=False,
        ),
        comparisons=comparisons,
    )
    assert result.categories == ["a1 / b1", "a1 / b2", "a2 / b1", "a2 / b2"]
    pairs = {(bracket.group_a_index, bracket.group_b_index) for bracket in result.brackets}
    assert pairs == {(0, 2), (1, 3)}
    for comparison in comparisons.comparisons:
        assert comparison.p_value_adjusted is not None
        by_b1 = comparison.by_levels == ["b1"]
        first = 0 if by_b1 else 1
        bracket = next(
            item
            for item in result.brackets
            if (item.group_a_index, item.group_b_index) == (first, first + 2)
        )
        assert bracket.p_value == pytest.approx(comparison.p_value_adjusted)
        assert bracket.label == stars_for_p_value(comparison.p_value_adjusted, 0.05)

    filtered = compute_n_way_anova_means_graph(
        analysis,
        NWayAnovaMeansGraphParams(
            analysis=analysis.params,
            show_comparison_brackets=True,
            bracket_by=[1],
            only_significant_brackets=True,
        ),
        comparisons=comparisons,
    )
    assert [(bracket.group_a_index, bracket.group_b_index) for bracket in filtered.brackets] == [
        (1, 3)
    ]


def test_adjusted_mean_graph_maps_simple_effects_with_by_factor_between_compared_factors() -> None:
    rows = _balanced_rows()
    analysis = _means(rows, margin=[0, 1, 2])
    comparisons = _comparisons(rows, [0, 2], by=[1])
    result = compute_n_way_anova_means_graph(
        analysis,
        NWayAnovaMeansGraphParams(
            analysis=analysis.params,
            show_comparison_brackets=True,
            bracket_by=[1],
            only_significant_brackets=False,
        ),
        comparisons=comparisons,
    )
    positions = {tuple(mean.level_indices): index for index, mean in enumerate(analysis.means)}
    for comparison in comparisons.comparisons:
        levels_a = dict(zip(comparison.margin, comparison.margin_level_indices_a, strict=True))
        levels_b = dict(zip(comparison.margin, comparison.margin_level_indices_b, strict=True))
        by_levels = dict(zip(comparison.by, comparison.by_level_indices, strict=True))
        first = positions[(levels_a[0], by_levels[1], levels_a[2])]
        second = positions[(levels_b[0], by_levels[1], levels_b[2])]
        bracket = next(
            item
            for item in result.brackets
            if (item.group_a_index, item.group_b_index) == (first, second)
        )
        assert bracket.p_value == pytest.approx(float(comparison.p_value_adjusted or 0.0))
    assert len(result.brackets) == len(comparisons.comparisons)


def test_adjusted_mean_graph_rejects_brackets_from_other_comparison_request() -> None:
    rows = _balanced_rows()
    analysis = _means(rows, margin=[0, 1])
    comparisons = _comparisons(rows, [0, 1])
    with pytest.raises(GraphInputError, match="plotted margin and the selected by factors"):
        compute_n_way_anova_means_graph(
            analysis,
            NWayAnovaMeansGraphParams(
                analysis=analysis.params,
                show_comparison_brackets=True,
                bracket_by=[1],
                only_significant_brackets=False,
            ),
            comparisons=comparisons,
        )


def test_adjusted_mean_graph_skips_non_estimable_means_and_unavailable_comparisons() -> None:
    rows: list[list[str | None]] = []
    for a in ("a1", "a2"):
        for b in ("b1", "b2"):
            for c in ("c1", "c2"):
                if a == "a1" and b == "b1" and c == "c1":
                    continue
                for rep in range(2):
                    value = 4.0 + 2.0 * (a == "a2") + (b == "b2") + 0.5 * (c == "c2") + 0.2 * rep
                    rows.append([f"{value:.12g}", a, b, c])
    analysis = _means(rows)
    comparisons = _comparisons(rows, [0])
    result = compute_n_way_anova_means_graph(
        analysis,
        NWayAnovaMeansGraphParams(
            analysis=analysis.params,
            show_comparison_brackets=True,
        ),
        comparisons=comparisons,
    )
    assert result.categories == ["a2"]
    assert result.figure.data[0]["y"] == pytest.approx([analysis.means[1].estimate])
    assert result.brackets == []
    assert any("1 non-estimable adjusted mean" in note for note in result.notes)
    assert any("1 unavailable comparison" in note for note in result.notes)


def test_adjusted_mean_graph_handles_no_plottable_means_and_style_escape() -> None:
    rows = [
        ["1", "a1", "b1", "c1"],
        ["2", "a1", "b2", "c1"],
        ["3", "a2", "b1", "c1"],
        ["4", "a2", "b2", "c1"],
    ]
    data = NWayAnovaInput(
        table_id=8,
        table_name="No residual",
        kind="multiple_variables",
        columns=COLUMNS,
        rows=rows,
    )
    analysis = compute_n_way_anova_means(
        data,
        NWayAnovaMeansParams(
            response_column=0,
            factor_columns=[1, 2],
            margins=[[0]],
            confidence_level=0.95,
            weights="proportional",
        ),
    )
    result = compute_n_way_anova_means_graph(
        analysis,
        NWayAnovaMeansGraphParams(
            analysis=analysis.params,
            style=NWayAnovaMeansGraphStyle(
                color="#aa3300",
                point_shape="diamond",
                point_size=12.0,
                title="<Adjusted>",
                x_axis_title="Factor levels",
                y_axis_title="Mean (units)",
            ),
        ),
    )
    assert result.categories == []
    assert result.figure.data == []
    assert result.figure.layout["title"]["text"] == "&lt;Adjusted&gt;"
    assert result.figure.layout["xaxis"]["title"]["text"] == "Factor levels"
    assert result.figure.layout["yaxis"]["title"]["text"] == "Mean (units)"
    assert any("non-estimable adjusted mean" in note for note in result.notes)
    assert any("No model-adjusted means could be plotted" in note for note in result.notes)


def test_adjusted_mean_graph_skips_comparison_without_holm_p_value() -> None:
    rows = _balanced_rows()
    analysis = _means(rows)
    comparisons = _comparisons(rows, [0])
    comparisons.comparisons[0].p_value_adjusted = None
    result = compute_n_way_anova_means_graph(
        analysis,
        NWayAnovaMeansGraphParams(
            analysis=analysis.params,
            show_comparison_brackets=True,
            only_significant_brackets=False,
        ),
        comparisons=comparisons,
    )
    assert result.brackets == []
    assert "shapes" not in result.figure.layout
    assert any("1 unavailable comparison" in note for note in result.notes)


def test_adjusted_mean_graph_rejects_more_than_100_brackets() -> None:
    rows: list[list[str | None]] = []
    for a_index in range(15):
        a = f"a{a_index}"
        for b in ("b1", "b2"):
            for c in ("c1", "c2"):
                for rep in range(2):
                    value = 10.0 + 0.4 * a_index + (b == "b2") + 0.5 * (c == "c2") + 0.1 * rep
                    rows.append([f"{value:.12g}", a, b, c])
    analysis = _means(rows)
    comparisons = _comparisons(rows, [0])
    with pytest.raises(GraphInputError, match="more than 100 brackets"):
        compute_n_way_anova_means_graph(
            analysis,
            NWayAnovaMeansGraphParams(
                analysis=analysis.params,
                show_comparison_brackets=True,
                only_significant_brackets=False,
            ),
            comparisons=comparisons,
        )


def test_adjusted_mean_graph_params_and_table_kind_validation() -> None:
    with pytest.raises(ValidationError, match="exactly one margin"):
        NWayAnovaMeansGraphParams(
            analysis=NWayAnovaMeansParams(
                response_column=0,
                factor_columns=[1, 2],
                margins=[[0], [1]],
                confidence_level=0.95,
                weights="proportional",
            )
        )
    with pytest.raises(ValidationError):
        NWayAnovaMeansGraphParams(alpha=0.0)
    with pytest.raises(ValidationError):
        NWayAnovaMeansGraphParams(alpha=1.0)

    def interaction_params(**overrides: object) -> NWayAnovaMeansGraphParams:
        params = NWayAnovaMeansParams(
            response_column=0,
            factor_columns=[1, 2, 3],
            margins=[[0, 1]],
            confidence_level=0.95,
            weights="proportional",
        )
        return NWayAnovaMeansGraphParams(analysis=params, **overrides)  # type: ignore[arg-type]

    valid = interaction_params(bracket_by=[1])
    assert valid.bracket_by == [1]
    with pytest.raises(ValidationError, match="must be in analysis.margins"):
        interaction_params(bracket_by=[2])
    with pytest.raises(ValidationError, match="increasing order without repeats"):
        interaction_params(bracket_by=[1, 0])
    with pytest.raises(ValidationError, match="increasing order without repeats"):
        interaction_params(bracket_by=[1, 1])
    with pytest.raises(ValidationError, match="leave at least one margin factor"):
        interaction_params(bracket_by=[0, 1])
