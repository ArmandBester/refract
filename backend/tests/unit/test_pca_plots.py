from __future__ import annotations

import json

from app.graphs.pca_plots import (
    build_pca_biplot,
    build_pca_loadings_plot,
    build_pca_scree_plot,
)
from app.stats.pca import compute_pca
from app.stats.pca_models import PcaColumn, PcaInput, PcaParams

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
    titles: list[str] | None = None,
    kind: str = "multiple_variables",
) -> PcaInput:
    column_titles = titles or ["A<1>", "B", "C"]
    return PcaInput(
        table_id=7,
        table_name="Measurements",
        kind=kind,
        columns=[PcaColumn(title=title, role="value") for title in column_titles],
        rows=ROWS if rows is None else rows,
    )


def make_params(**overrides: object) -> PcaParams:
    values: dict[str, object] = {
        "column_indices": [0, 1, 2],
        "components": 2,
        "parallel_analysis": True,
        "parallel_replicates": 25,
        "parallel_percentile": 95.0,
        "seed": 5,
    }
    values.update(overrides)
    return PcaParams(**values)


def test_pca_plots_use_result_values_and_escape_variable_titles() -> None:
    result = compute_pca(make_input(), make_params())
    assert result.available is True

    scree = build_pca_scree_plot(result)
    assert scree is not None
    assert scree.layout["title"]["text"] == "Scree plot"
    assert scree.layout["template"] == {}
    observed = next(trace for trace in scree.data if trace["name"] == "Observed eigenvalues")
    assert observed["x"] == [entry.component for entry in result.eigenvalues]
    assert observed["y"] == [entry.eigenvalue for entry in result.eigenvalues]
    parallel = next(trace for trace in scree.data if trace["name"] == "Parallel analysis threshold")
    assert parallel["x"] == [entry.component for entry in result.eigenvalues]
    assert parallel["y"] == result.parallel_analysis.thresholds
    kaiser = next(trace for trace in scree.data if trace["name"] == "Kaiser threshold (1)")
    assert kaiser["x"] == [0.5, len(result.eigenvalues) + 0.5]
    assert kaiser["y"] == [1.0, 1.0]
    assert scree.layout["xaxis"]["title"]["text"] == "Component"
    assert scree.layout["yaxis"]["title"]["text"] == "Eigenvalue"
    json.dumps(scree.model_dump(), allow_nan=False)

    loadings_plot = build_pca_loadings_plot(result)
    assert loadings_plot is not None
    assert loadings_plot.layout["title"]["text"] == "Loadings plot"
    assert loadings_plot.layout["template"] == {}
    heatmap = loadings_plot.data[0]
    assert heatmap["type"] == "heatmap"
    assert heatmap["x"] == ["PC1", "PC2"]
    assert heatmap["y"] == ["A&lt;1&gt;", "B", "C"]
    for variable_index in range(3):
        assert heatmap["z"][variable_index] == [
            result.loadings[0].loadings[variable_index].loading,
            result.loadings[1].loadings[variable_index].loading,
        ]
    json.dumps(loadings_plot.model_dump(), allow_nan=False)

    biplot = build_pca_biplot(result)
    assert biplot is not None
    assert biplot.layout["title"]["text"] == "PCA biplot"
    assert biplot.layout["template"] == {}
    assert biplot.layout["yaxis"]["scaleanchor"] == "x"
    assert biplot.layout["yaxis"]["scaleratio"] == 1
    assert "PC1" in biplot.layout["xaxis"]["title"]["text"]
    assert "PC2" in biplot.layout["yaxis"]["title"]["text"]
    scores = biplot.data[0]
    assert scores["name"] == "Scores"
    assert scores["x"] == [score.scores[0] for score in result.scores]
    assert scores["y"] == [score.scores[1] for score in result.scores]
    assert len(biplot.data) == 2
    assert biplot.data[1]["name"] == "Loadings"
    assert len(biplot.layout["annotations"]) == 6
    for index, title in enumerate(["A&lt;1&gt;", "B", "C"]):
        arrow = biplot.layout["annotations"][2 * index]
        label = biplot.layout["annotations"][2 * index + 1]
        x_value = result.loadings[0].loadings[index].loading
        y_value = result.loadings[1].loadings[index].loading
        assert arrow["x"] == x_value
        assert arrow["y"] == y_value
        assert arrow["ax"] == 0
        assert arrow["ay"] == 0
        assert arrow["showarrow"] is True
        assert arrow["text"] == ""
        assert label["x"] == x_value
        assert label["y"] == y_value
        assert label["showarrow"] is False
        assert label["text"] == title
        assert label["xanchor"] == ("left" if x_value >= 0 else "right")
        assert label["yanchor"] == ("bottom" if y_value >= 0 else "top")
    assert len(biplot.layout["shapes"]) == 2
    json.dumps(biplot.model_dump(), allow_nan=False)


def test_pca_plots_return_none_when_not_available_or_biplot_needs_two_components() -> None:
    constant_rows = [[str(index), "5", str(index + 1)] for index in range(6)]
    unavailable = compute_pca(make_input(constant_rows), make_params())
    assert unavailable.available is False
    assert build_pca_scree_plot(unavailable) is None
    assert build_pca_loadings_plot(unavailable) is None
    assert build_pca_biplot(unavailable) is None

    collinear_rows = [[str(index), str(index * 2), str(-index)] for index in range(1, 6)]
    collinear = compute_pca(
        make_input(
            collinear_rows,
            titles=["A", "B", "C"],
        ),
        make_params(column_indices=[0, 1, 2], components=3, parallel_analysis=False),
    )
    assert collinear.reported_components == 1
    assert build_pca_scree_plot(collinear) is not None
    assert build_pca_loadings_plot(collinear) is not None
    assert build_pca_biplot(collinear) is None
