"""Principal component analysis on Multiple variables tables."""

from __future__ import annotations

import math

import numpy as np

from app.stats.column_data import cell_at, classify_cell
from app.stats.pca_checks import build_pca_checks
from app.stats.pca_models import (
    PcaComponentLoadings,
    PcaEigenvalue,
    PcaInput,
    PcaInputError,
    PcaKaiser,
    PcaParallelAnalysis,
    PcaParams,
    PcaResult,
    PcaScore,
    PcaVariableLoading,
    PcaVariableSummary,
)
from app.stats.pca_parallel import MAX_PARALLEL_CELLS, parallel_thresholds
from app.stats.pca_summary import build_pca_summary

KAISER_THRESHOLD = 1.0


def _validate_selection(data: PcaInput, params: PcaParams) -> tuple[list[int], list[str]]:
    if data.kind != "multiple_variables":
        raise PcaInputError("PCA is supported for Multiple variables tables.")
    if not data.columns:
        raise PcaInputError("The table has no columns.")
    if any(column.role != "value" for column in data.columns):
        raise PcaInputError("Multiple variables tables only allow value columns.")
    column_count = len(data.columns)
    indices = params.column_indices
    if len(indices) < 2:
        raise PcaInputError("Choose at least two columns.")
    if len(set(indices)) != len(indices):
        raise PcaInputError("Selected columns cannot repeat.")
    for index in indices:
        if index < 0 or index >= column_count:
            raise PcaInputError(f"Selected column index {index} is outside the table.")
    if params.components < 1:
        raise PcaInputError("Component count must be at least 1.")
    if params.components > len(indices):
        raise PcaInputError(
            f"Component count {params.components} cannot be more than the "
            f"{len(indices)} selected columns."
        )
    titles = [data.columns[index].title for index in indices]
    return indices, titles


def _select_rows(
    data: PcaInput,
    indices: list[int],
) -> tuple[list[int], np.ndarray]:
    row_indices: list[int] = []
    parsed_rows: list[list[float]] = []
    for row_index, row in enumerate(data.rows):
        values: list[float] = []
        complete = True
        for column_index in indices:
            kind, value = classify_cell(cell_at(row, column_index))
            if kind != "value" or value is None:
                complete = False
                break
            values.append(value)
        if complete:
            row_indices.append(row_index)
            parsed_rows.append(values)
    if not parsed_rows:
        raise PcaInputError("No rows have complete numeric values for the selected columns.")
    return row_indices, np.asarray(parsed_rows, dtype=float)


def _unavailable_result(
    data: PcaInput,
    params: PcaParams,
    note: str,
    *,
    column_indices: list[int],
    column_titles: list[str],
    n_rows_used: int,
    n_rows_excluded: int,
) -> PcaResult:
    parallel_note = (
        "Parallel analysis is off."
        if not params.parallel_analysis
        else "PCA is not available, so parallel analysis was not run."
    )
    result = PcaResult(
        table_id=data.table_id,
        table_name=data.table_name,
        kind=data.kind,
        params=params,
        available=False,
        note=note,
        n_rows_used=n_rows_used,
        n_rows_excluded=n_rows_excluded,
        column_indices=column_indices,
        column_titles=column_titles,
        available_components=0,
        reported_components=0,
        kaiser=PcaKaiser(threshold=KAISER_THRESHOLD, retained_components=0),
        parallel_analysis=PcaParallelAnalysis(
            available=False,
            replicates=params.parallel_replicates,
            percentile=params.parallel_percentile,
            seed=params.seed,
            thresholds=[],
            retained_components=None,
            note=parallel_note,
        ),
    )
    result.checks = build_pca_checks(result)
    result.summary = build_pca_summary(result)
    return result


def _apply_sign_rule(loadings: np.ndarray, scores: np.ndarray) -> None:
    for component in range(loadings.shape[1]):
        vector = loadings[:, component]
        largest = int(np.argmax(np.abs(vector)))
        if vector[largest] < 0:
            loadings[:, component] = -vector
            scores[:, component] = -scores[:, component]


def compute_pca(data: PcaInput, params: PcaParams) -> PcaResult:
    """Run correlation PCA with Kaiser and Horn parallel-analysis retention."""
    column_indices, column_titles = _validate_selection(data, params)
    row_indices, values = _select_rows(data, column_indices)
    n_rows_used = len(row_indices)
    n_rows_excluded = len(data.rows) - n_rows_used
    n_columns = len(column_indices)

    if n_rows_used < 2:
        return _unavailable_result(
            data,
            params,
            f"At least 2 complete rows are required for PCA; found {n_rows_used}.",
            column_indices=column_indices,
            column_titles=column_titles,
            n_rows_used=n_rows_used,
            n_rows_excluded=n_rows_excluded,
        )

    means = values.mean(axis=0)
    standard_deviations = values.std(axis=0, ddof=1)
    if any(
        not math.isfinite(float(value))
        for value in (*means.tolist(), *standard_deviations.tolist())
    ):
        return _unavailable_result(
            data,
            params,
            "PCA could not be computed because a selected column contains values that are "
            "too large or too small.",
            column_indices=column_indices,
            column_titles=column_titles,
            n_rows_used=n_rows_used,
            n_rows_excluded=n_rows_excluded,
        )

    constant_indices = [
        index for index, value in enumerate(standard_deviations.tolist()) if value <= 0.0
    ]
    if constant_indices:
        names = ", ".join(column_titles[index] for index in constant_indices)
        return _unavailable_result(
            data,
            params,
            f"Selected column(s) have zero variance: {names}. Remove them or choose other columns.",
            column_indices=column_indices,
            column_titles=column_titles,
            n_rows_used=n_rows_used,
            n_rows_excluded=n_rows_excluded,
        )

    if (
        params.parallel_analysis
        and params.parallel_replicates * n_rows_used * n_columns > MAX_PARALLEL_CELLS
    ):
        raise PcaInputError(
            "Parallel analysis is too large for these data: "
            f"{n_rows_used} rows x {n_columns} columns x {params.parallel_replicates} "
            f"replicates exceeds the limit of {MAX_PARALLEL_CELLS} cells. Reduce the "
            "selected columns, rows, or replicates, or turn parallel analysis off."
        )

    scaled = (values - means) / standard_deviations
    if not np.all(np.isfinite(scaled)):
        return _unavailable_result(
            data,
            params,
            "PCA could not be computed because a selected column contains values that are "
            "too large or too small.",
            column_indices=column_indices,
            column_titles=column_titles,
            n_rows_used=n_rows_used,
            n_rows_excluded=n_rows_excluded,
        )
    try:
        left, singular_values, right_transposed = np.linalg.svd(scaled, full_matrices=False)
    except np.linalg.LinAlgError:
        return _unavailable_result(
            data,
            params,
            "PCA could not be computed for these data.",
            column_indices=column_indices,
            column_titles=column_titles,
            n_rows_used=n_rows_used,
            n_rows_excluded=n_rows_excluded,
        )
    if not (
        np.all(np.isfinite(left))
        and np.all(np.isfinite(singular_values))
        and np.all(np.isfinite(right_transposed))
    ):
        return _unavailable_result(
            data,
            params,
            "PCA could not be computed for these data.",
            column_indices=column_indices,
            column_titles=column_titles,
            n_rows_used=n_rows_used,
            n_rows_excluded=n_rows_excluded,
        )
    eigenvalues_all = (singular_values**2) / (n_rows_used - 1)
    largest_eigenvalue = float(eigenvalues_all[0]) if eigenvalues_all.size else 0.0
    tolerance = max(n_rows_used, n_columns) * float(np.finfo(float).eps) * largest_eigenvalue
    positive_indices = [
        index for index, value in enumerate(eigenvalues_all.tolist()) if value > tolerance
    ]
    eigenvalues = eigenvalues_all[positive_indices]
    loadings = right_transposed.T[:, positive_indices]
    scores = (left * singular_values)[:, positive_indices]
    _apply_sign_rule(loadings, scores)

    available_components = int(eigenvalues.size)
    total_eigenvalue = float(np.sum(eigenvalues))
    proportions = eigenvalues / total_eigenvalue
    cumulative = np.cumsum(proportions)
    kaiser_flags = [bool(value > KAISER_THRESHOLD) for value in eigenvalues.tolist()]
    reported_components = min(params.components, available_components)

    parallel_flags: list[bool | None]
    if params.parallel_analysis:
        thresholds_all = parallel_thresholds(
            n_rows=n_rows_used,
            n_columns=n_columns,
            replicates=params.parallel_replicates,
            percentile=params.parallel_percentile,
            seed=params.seed,
        )
        thresholds = thresholds_all[:available_components]
        parallel_flags = [
            bool(eigenvalues[index] > thresholds[index]) for index in range(available_components)
        ]
        parallel = PcaParallelAnalysis(
            available=True,
            replicates=params.parallel_replicates,
            percentile=params.parallel_percentile,
            seed=params.seed,
            thresholds=[float(value) for value in thresholds],
            retained_components=sum(1 for flag in parallel_flags if flag),
            note=None,
        )
    else:
        parallel_flags = [None] * available_components
        parallel = PcaParallelAnalysis(
            available=False,
            replicates=params.parallel_replicates,
            percentile=params.parallel_percentile,
            seed=params.seed,
            thresholds=[],
            retained_components=None,
            note="Parallel analysis is off.",
        )

    variables = [
        PcaVariableSummary(
            column_index=column_indices[index],
            column=column_titles[index],
            mean=float(means[index]),
            standard_deviation=float(standard_deviations[index]),
        )
        for index in range(n_columns)
    ]
    eigenvalue_rows = [
        PcaEigenvalue(
            component=index + 1,
            eigenvalue=float(eigenvalues[index]),
            proportion_of_variance=float(proportions[index]),
            cumulative_proportion=float(cumulative[index]),
            kaiser_retained=kaiser_flags[index],
            parallel_retained=parallel_flags[index],
        )
        for index in range(available_components)
    ]
    loading_rows = [
        PcaComponentLoadings(
            component=component + 1,
            loadings=[
                PcaVariableLoading(
                    column_index=column_indices[variable_index],
                    column=column_titles[variable_index],
                    loading=float(loadings[variable_index, component]),
                )
                for variable_index in range(n_columns)
            ],
        )
        for component in range(reported_components)
    ]
    score_rows = [
        PcaScore(
            row_index=row_indices[row],
            scores=[float(scores[row, component]) for component in range(reported_components)],
        )
        for row in range(n_rows_used)
    ]

    result = PcaResult(
        table_id=data.table_id,
        table_name=data.table_name,
        kind=data.kind,
        params=params,
        available=True,
        note=None,
        n_rows_used=n_rows_used,
        n_rows_excluded=n_rows_excluded,
        column_indices=column_indices,
        column_titles=column_titles,
        available_components=available_components,
        reported_components=reported_components,
        kaiser=PcaKaiser(
            threshold=KAISER_THRESHOLD,
            retained_components=sum(kaiser_flags),
        ),
        parallel_analysis=parallel,
        variables=variables,
        eigenvalues=eigenvalue_rows,
        loadings=loading_rows,
        scores=score_rows,
    )
    result.checks = build_pca_checks(result)
    result.summary = build_pca_summary(result)
    return result


__all__ = [
    "PcaInput",
    "PcaInputError",
    "PcaParams",
    "PcaResult",
    "compute_pca",
]
