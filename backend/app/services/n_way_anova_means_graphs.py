from __future__ import annotations

from sqlalchemy.orm import Session

from app.graphs.export import RenderedGraphExport, render_graph_export
from app.graphs.models import GraphExportParams, GraphInputError
from app.graphs.n_way_anova_means import compute_n_way_anova_means_graph
from app.graphs.n_way_anova_means_models import (
    NWayAnovaMeansGraphParams,
    NWayAnovaMeansGraphResult,
    NWayAnovaMeansGraphSettingsResult,
)
from app.jobs.analysis_executor import AnalysisExecutor, validate_analysis_result
from app.models import DataTable
from app.services.graphs import (
    clear_graph_settings,
    store_graph_settings,
    stored_graph_settings,
)
from app.stats.n_way_anova_comparisons_models import (
    NWayAnovaComparisonRequest,
    NWayAnovaComparisonsParams,
    NWayAnovaComparisonsResult,
)
from app.stats.n_way_anova_means_models import NWayAnovaMeansResult

__all__ = [
    "clear_n_way_anova_means_graph_settings",
    "export_n_way_anova_means_graph_table",
    "get_n_way_anova_means_graph_settings",
    "n_way_anova_means_graph_table",
    "save_n_way_anova_means_graph_settings",
]


def _require_n_way_anova_means_table(table: DataTable) -> None:
    if table.kind != "multiple_variables":
        raise GraphInputError(
            "N-way ANOVA adjusted-mean graphs are supported for Multiple variables tables."
        )


def _comparison_params(params: NWayAnovaMeansGraphParams) -> NWayAnovaComparisonsParams:
    analysis = params.analysis
    plotted_margin = analysis.margins[0]
    return NWayAnovaComparisonsParams(
        response_column=analysis.response_column,
        factor_columns=analysis.factor_columns,
        requests=[
            NWayAnovaComparisonRequest(
                margin=[
                    position for position in plotted_margin if position not in params.bracket_by
                ],
                by=list(params.bracket_by),
            ),
        ],
        confidence_level=analysis.confidence_level,
        weights=analysis.weights,
        adjustment="holm",
    )


def n_way_anova_means_graph_table(
    db: Session,
    executor: AnalysisExecutor,
    table: DataTable,
    params: NWayAnovaMeansGraphParams,
) -> NWayAnovaMeansGraphResult:
    """Build an adjusted-mean graph from validated N-way ANOVA analyses."""
    _require_n_way_anova_means_table(table)
    execution = executor.run(db, table, "n-way-anova-means", params.analysis)
    analysis = validate_analysis_result(NWayAnovaMeansResult, execution.result)
    comparisons: NWayAnovaComparisonsResult | None = None
    if params.show_comparison_brackets:
        comparison_execution = executor.run(
            db, table, "n-way-anova-comparisons", _comparison_params(params)
        )
        comparisons = validate_analysis_result(
            NWayAnovaComparisonsResult, comparison_execution.result
        )
    return compute_n_way_anova_means_graph(analysis, params, comparisons=comparisons)


def export_n_way_anova_means_graph_table(
    db: Session,
    executor: AnalysisExecutor,
    table: DataTable,
    params: NWayAnovaMeansGraphParams,
    export_params: GraphExportParams,
) -> RenderedGraphExport:
    result = n_way_anova_means_graph_table(db, executor, table, params)
    return render_graph_export(
        result.figure,
        export_params,
        filename_stem=f"{table.name}-n-way-anova-means",
    )


def get_n_way_anova_means_graph_settings(table: DataTable) -> NWayAnovaMeansGraphSettingsResult:
    _require_n_way_anova_means_table(table)
    saved = stored_graph_settings(table, NWayAnovaMeansGraphParams)
    if saved is not None:
        return NWayAnovaMeansGraphSettingsResult(table_id=table.id, params=saved, saved=True)
    return NWayAnovaMeansGraphSettingsResult(
        table_id=table.id,
        params=NWayAnovaMeansGraphParams(),
        saved=False,
    )


def save_n_way_anova_means_graph_settings(
    db: Session, table: DataTable, params: NWayAnovaMeansGraphParams
) -> NWayAnovaMeansGraphSettingsResult:
    _require_n_way_anova_means_table(table)
    store_graph_settings(db, table, params)
    return NWayAnovaMeansGraphSettingsResult(table_id=table.id, params=params, saved=True)


def clear_n_way_anova_means_graph_settings(
    db: Session, table: DataTable
) -> NWayAnovaMeansGraphSettingsResult:
    _require_n_way_anova_means_table(table)
    clear_graph_settings(db, table)
    return NWayAnovaMeansGraphSettingsResult(
        table_id=table.id,
        params=NWayAnovaMeansGraphParams(),
        saved=False,
    )
