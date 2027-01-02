from __future__ import annotations

import json
from pathlib import Path

from app.stats.area_under_curve import compute_area_under_curve
from app.stats.area_under_curve_models import (
    AreaUnderCurveColumn,
    AreaUnderCurveInput,
    AreaUnderCurveParams,
)
from tests.golden.golden_checks import assert_close, load_expected, load_table

GOLDEN_DIR = Path(__file__).parent / "area_under_curve"


def _assert_close(actual: float | None, expected: float | None, *, label: str) -> None:
    assert_close(actual, expected, label=label, rtol=1e-9, atol=1e-12)


def _input() -> AreaUnderCurveInput:
    header, body = load_table(GOLDEN_DIR)
    columns = [AreaUnderCurveColumn(title=header[0], role="x")]
    columns.extend(
        AreaUnderCurveColumn(title=title, role="y") for title in header[1:]
    )
    return AreaUnderCurveInput(
        table_id=93,
        table_name="Area under the curve golden data",
        kind="xy",
        columns=columns,
        rows=body,
    )


def test_area_under_curve_golden_against_r() -> None:
    expected = load_expected(GOLDEN_DIR)
    assert len(expected["cases"]) >= 1

    for case in expected["cases"]:
        params = AreaUnderCurveParams(**case["params"])
        result = compute_area_under_curve(_input(), params)
        label = case["name"]

        assert result.table_id == case["result"]["table_id"]
        assert result.table_name == case["result"]["table_name"]
        assert result.kind == case["result"]["kind"]
        assert result.x_column_title == case["result"]["x_column_title"]

        want = case["result"]
        assert len(result.y_results) == len(want["y_results"])
        for actual_y, want_y in zip(result.y_results, want["y_results"], strict=True):
            assert actual_y.column_index == want_y["column_index"]
            assert actual_y.title == want_y["title"]
            assert actual_y.n_pairs == want_y["n_pairs"]
            assert actual_y.missing_pairs == want_y["missing_pairs"]
            assert actual_y.non_numeric_pairs == want_y["non_numeric_pairs"]
            _assert_close(actual_y.auc, want_y["auc"], label=f"{label}.auc")
            if "normalized_auc" in want_y:
                _assert_close(
                    actual_y.normalized_auc,
                    want_y["normalized_auc"],
                    label=f"{label}.normalized_auc",
                )

        assert result.checks
        assert all(check.detail for check in result.checks)
        assert result.summary
        json.dumps(result.model_dump(), allow_nan=False)
