from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from app.stats.pca import compute_pca
from app.stats.pca_models import PcaColumn, PcaInput, PcaParams
from app.stats.pca_parallel import parallel_thresholds_from_samples

GOLDEN_DIR = Path(__file__).parent / "pca"


def _assert_close(actual: float, expected: float, *, label: str) -> None:
    assert actual == pytest.approx(expected, rel=1e-6, abs=1e-9), (
        f"{label}: expected {expected!r}, got {actual!r}"
    )


def _load_input(case: dict[str, Any]) -> PcaInput:
    with (GOLDEN_DIR / case["input_file"]).open(newline="", encoding="utf-8") as handle:
        raw_rows = list(csv.reader(handle))
    header = raw_rows[0]
    rows: list[list[str | None]] = [
        [cell if cell != "" else None for cell in row] for row in raw_rows[1:]
    ]
    columns = [PcaColumn(title=title, role="value") for title in header]
    return PcaInput(
        table_id=42,
        table_name="PCA golden data",
        kind="multiple_variables",
        columns=columns,
        rows=rows,
    )


def test_pca_golden_against_r() -> None:
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    samples_payload = json.loads((GOLDEN_DIR / "parallel_normals.json").read_text(encoding="utf-8"))
    samples = np.asarray(samples_payload["values"], dtype=float)
    assert samples.shape == (
        samples_payload["replicates"],
        samples_payload["n"],
        samples_payload["p"],
    )

    cases = {case["name"]: case for case in expected["cases"]}
    assert {"basic", "small_n", "missing_rows", "two_columns"} <= set(cases)

    for case in expected["cases"]:
        params = PcaParams(**case["params"])
        result = compute_pca(_load_input(case), params)
        label = str(case["name"])

        assert result.table_id == 42, label
        assert result.table_name == "PCA golden data", label
        assert result.kind == "multiple_variables", label
        assert result.params == params, label
        assert result.available is case["available"], label
        assert result.note == case["note"], label
        assert result.n_rows_used == case["n_rows_used"], label
        assert result.n_rows_excluded == case["n_rows_excluded"], label
        assert result.column_indices == case["column_indices"], label
        assert result.column_titles == case["column_titles"], label
        assert result.available_components == case["available_components"], label
        assert result.reported_components == case["reported_components"], label
        json.dumps(result.model_dump(), allow_nan=False)

        assert len(result.variables) == len(case["variables"]), f"{label}: variables"
        for variable, want_variable in zip(result.variables, case["variables"], strict=True):
            assert variable.column_index == want_variable["column_index"], label
            assert variable.column == want_variable["column"], label
            _assert_close(
                variable.mean,
                want_variable["mean"],
                label=f"{label}.{variable.column}.mean",
            )
            _assert_close(
                variable.standard_deviation,
                want_variable["standard_deviation"],
                label=f"{label}.{variable.column}.sd",
            )

        assert len(result.eigenvalues) == len(case["eigenvalues"]), f"{label}: eigenvalues"
        for eigenvalue, want_eigenvalue in zip(
            result.eigenvalues, case["eigenvalues"], strict=True
        ):
            prefix = f"{label}.PC{want_eigenvalue['component']}"
            assert eigenvalue.component == want_eigenvalue["component"], prefix
            _assert_close(
                eigenvalue.eigenvalue,
                want_eigenvalue["eigenvalue"],
                label=f"{prefix}.eigenvalue",
            )
            _assert_close(
                eigenvalue.proportion_of_variance,
                want_eigenvalue["proportion_of_variance"],
                label=f"{prefix}.proportion",
            )
            _assert_close(
                eigenvalue.cumulative_proportion,
                want_eigenvalue["cumulative_proportion"],
                label=f"{prefix}.cumulative",
            )
            assert eigenvalue.kaiser_retained is want_eigenvalue["kaiser_retained"], prefix
            assert eigenvalue.parallel_retained is want_eigenvalue["parallel_retained"], (
                f"{prefix}.parallel_retained"
            )

        assert result.kaiser.threshold == case["kaiser"]["threshold"], label
        assert result.kaiser.retained_components == case["kaiser"]["retained_components"], label

        want_parallel = case["parallel_analysis"]
        parallel = result.parallel_analysis
        assert parallel.available is want_parallel["available"], label
        assert parallel.replicates == want_parallel["replicates"], label
        assert parallel.percentile == want_parallel["percentile"], label
        assert parallel.seed == want_parallel["seed"], label
        assert parallel.note == want_parallel["note"], label
        assert len(parallel.thresholds) == len(want_parallel["thresholds"]), label
        assert parallel.retained_components == want_parallel["retained_components"], label
        if want_parallel["available"]:
            assert parallel.retained_components is not None, label
            assert 0 <= parallel.retained_components <= result.available_components, label
            for eigenvalue, threshold in zip(result.eigenvalues, parallel.thresholds, strict=True):
                assert eigenvalue.parallel_retained is (eigenvalue.eigenvalue > threshold), (
                    f"{label}: parallel flag"
                )
            assert parallel.retained_components == sum(
                entry.parallel_retained is True for entry in result.eigenvalues
            ), label
        else:
            assert parallel.retained_components is None, label

        assert len(result.loadings) == len(case["loadings"]), f"{label}: loadings"
        for component, want_component in zip(result.loadings, case["loadings"], strict=True):
            prefix = f"{label}.loadings.PC{want_component['component']}"
            assert component.component == want_component["component"], prefix
            assert len(component.loadings) == len(want_component["loadings"]), prefix
            for loading, want_loading in zip(
                component.loadings, want_component["loadings"], strict=True
            ):
                assert loading.column_index == want_loading["column_index"], prefix
                assert loading.column == want_loading["column"], prefix
                _assert_close(
                    loading.loading,
                    want_loading["loading"],
                    label=f"{prefix}.{loading.column}",
                )

        assert len(result.scores) == len(case["scores"]), f"{label}: scores"
        for score, want_score in zip(result.scores, case["scores"], strict=True):
            assert score.row_index == want_score["row_index"], f"{label}: score row"
            assert len(score.scores) == len(want_score["scores"]), f"{label}: score values"
            for value, want_value in zip(score.scores, want_score["scores"], strict=True):
                _assert_close(value, want_value, label=f"{label}.score")

        assert result.checks, f"{label}: checks"
        assert all(check.detail for check in result.checks), f"{label}: check detail"
        assert "Principal component analysis" in result.summary, f"{label}: summary"

    basic = cases["basic"]
    thresholds = parallel_thresholds_from_samples(
        samples, float(basic["parallel_analysis"]["percentile"])
    )
    want_thresholds = basic["parallel_analysis"]["thresholds"]
    assert len(thresholds) >= len(want_thresholds)
    for actual, expected_value in zip(
        thresholds[: len(want_thresholds)], want_thresholds, strict=True
    ):
        _assert_close(actual, expected_value, label="parallel_samples.threshold")
