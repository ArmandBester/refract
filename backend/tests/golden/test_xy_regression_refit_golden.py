from pathlib import Path

from app.graphs.models import GraphColumnSpec, XyGraphInput, XyGraphParams
from app.graphs.xy import compute_xy_graph
from tests.golden.golden_checks import assert_close, load_expected, load_table

GOLDEN_DIR = Path(__file__).resolve().parents[1] / "golden" / "xy_regression_refit"


def test_xy_regression_refit_golden_against_r() -> None:
    titles, rows = load_table(GOLDEN_DIR)
    expected = load_expected(GOLDEN_DIR)

    columns = [
        GraphColumnSpec(title=title, role="x" if index == 0 else "y")
        for index, title in enumerate(titles)
    ]
    data = XyGraphInput(
        table_id=1,
        table_name="XY refit golden",
        kind="xy",
        columns=columns,
        rows=rows,
    )
    result = compute_xy_graph(
        data,
        XyGraphParams(graph_type="regression", refit_omitted_indices=expected["refit_flagged_indices"]),
    )

    assert result.refit_flagged_indices == expected["refit_flagged_indices"]
    assert len(result.refit_comparisons) == len(expected["refit_comparisons"])
    for comparison, expected_comparison in zip(
        result.refit_comparisons, expected["refit_comparisons"], strict=True
    ):
        assert comparison.omitted_indices == expected_comparison["omitted_indices"]

        assert_close(
            comparison.original.slope,
            float(expected_comparison["original"]["slope"]),
            label="original.slope",
            rtol=1e-9,
            atol=1e-12,
        )
        assert_close(
            comparison.original.intercept,
            float(expected_comparison["original"]["intercept"]),
            label="original.intercept",
            rtol=1e-9,
            atol=1e-12,
        )
        assert_close(
            comparison.original.r_squared,
            float(expected_comparison["original"]["r_squared"]),
            label="original.r_squared",
            rtol=1e-9,
            atol=1e-12,
        )
        assert comparison.original.point_count == int(
            expected_comparison["original"]["point_count"]
        )

        assert_close(
            comparison.refit.slope,
            float(expected_comparison["refit"]["slope"]),
            label="refit.slope",
            rtol=1e-9,
            atol=1e-12,
        )
        assert_close(
            comparison.refit.intercept,
            float(expected_comparison["refit"]["intercept"]),
            label="refit.intercept",
            rtol=1e-9,
            atol=1e-12,
        )
        assert_close(
            comparison.refit.r_squared,
            float(expected_comparison["refit"]["r_squared"]),
            label="refit.r_squared",
            rtol=1e-9,
            atol=1e-12,
        )
        assert comparison.refit.point_count == int(expected_comparison["refit"]["point_count"])
