from __future__ import annotations

import json
from pathlib import Path


from app.graphs.pca_plots import (
    build_pca_biplot,
    build_pca_loadings_plot,
    build_pca_scree_plot,
)
from app.stats.pca import compute_pca
from app.stats.pca_models import PcaColumn, PcaInput, PcaParams
from tests.golden.golden_checks import assert_close_sequence, load_expected, load_json, load_table

GOLDEN_DIR = Path(__file__).parent / "pca"


def _load_input(case: dict) -> PcaInput:
    header, rows = load_table(GOLDEN_DIR, case["input_file"])
    columns = [PcaColumn(title=title, role="value") for title in header]
    return PcaInput(
        table_id=42,
        table_name="PCA golden data",
        kind="multiple_variables",
        columns=columns,
        rows=rows,
    )


def test_pca_plots_match_golden() -> None:
    expected = load_expected(GOLDEN_DIR)

    for case in expected["cases"]:
        params = PcaParams(**case["params"])
        result = compute_pca(_load_input(case), params)
        label = str(case["name"])

        scree = build_pca_scree_plot(result)
        if result.available and result.eigenvalues:
            assert scree is not None
            eigenvalues = [entry.eigenvalue for entry in result.eigenvalues]
            assert_close_sequence(
                scree.data[0]["y"],
                eigenvalues,
                label=f"{label}.scree",
                rtol=1e-6,
                atol=1e-9,
            )
            assert scree.data[0]["x"] == [entry.component for entry in result.eigenvalues]
        else:
            assert scree is None

        loadings = build_pca_loadings_plot(result)
        if result.available and result.loadings and result.variables:
            assert loadings is not None
            first = loadings.data[0]
            assert first["type"] == "heatmap"
            assert first["x"] == [f"PC{c.component}" for c in result.loadings]
            assert first["y"] == [v.column for v in result.variables]
        else:
            assert loadings is None

        biplot = build_pca_biplot(result)
        if (
            result.available
            and result.reported_components >= 2
            and len(result.loadings) >= 2
            and result.scores
            and len(result.eigenvalues) >= 2
        ):
            assert biplot is not None
            score_trace = biplot.data[0]
            assert score_trace["type"] == "scatter"
            assert score_trace["x"] == [score.scores[0] for score in result.scores]
            assert score_trace["y"] == [score.scores[1] for score in result.scores]
        else:
            assert biplot is None

        json.dumps(result.model_dump(), allow_nan=False)
