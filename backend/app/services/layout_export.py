from __future__ import annotations

from typing import Any

import plotly.graph_objects as go
from plotly.subplots import make_subplots
from sqlalchemy.orm import Session

from app.graphs.export import RenderedGraphExport, render_graph_export
from app.graphs.models import FigurePayload, GraphExportParams
from app.jobs.analysis_executor import AnalysisExecutor
from app.models import DataTable
from app.services import (
    auc_graphs,
    bland_altman_graphs,
    bubble_graphs,
    contingency_graphs,
    graphs,
    n_way_anova_means_graphs,
    pie_graphs,
    roc_graphs,
    survival_graphs,
)
from app.services.layouts import get_layout


def _panel_figure(
    db: Session, executor: AnalysisExecutor, table: DataTable, family: str
) -> FigurePayload:
    if family == "column":
        return graphs.column_graph_table(
            db, executor, table, graphs.get_column_graph_settings(table).params
        ).figure
    if family == "xy":
        return graphs.xy_graph_table(
            table, graphs.get_xy_graph_settings(table).params
        ).figure
    if family == "grouped":
        return graphs.grouped_graph_table(
            db, executor, table, graphs.get_grouped_graph_settings(table).params
        ).figure
    if family == "volcano":
        return graphs.volcano_graph_table(
            db, executor, table, graphs.get_volcano_graph_settings(table).params
        ).figure
    if family == "contingency":
        return contingency_graphs.contingency_graph_table(
            table, contingency_graphs.get_contingency_graph_settings(table).params
        ).figure
    if family == "survival":
        return survival_graphs.survival_graph_table(
            db, executor, table, survival_graphs.get_survival_graph_settings(table).params
        ).figure
    if family == "pie":
        return pie_graphs.pie_graph_table(
            db, executor, table, pie_graphs.get_pie_graph_settings(table).params
        ).figure
    if family == "roc":
        return roc_graphs.roc_graph_table(
            db, executor, table, roc_graphs.get_roc_graph_settings(table).params
        ).figure
    if family == "auc":
        return auc_graphs.auc_graph_table(
            db, executor, table, auc_graphs.get_auc_graph_settings(table).params
        ).figure
    if family == "bland-altman":
        return bland_altman_graphs.bland_altman_graph_table(
            db, executor, table, bland_altman_graphs.get_bland_altman_graph_settings(table).params
        ).figure
    if family == "n-way-anova-means":
        settings = n_way_anova_means_graphs.get_n_way_anova_means_graph_settings(table)
        return n_way_anova_means_graphs.n_way_anova_means_graph_table(
            db, executor, table, settings.params
        ).figure
    if family == "bubble":
        return bubble_graphs.bubble_graph_table(
            table, bubble_graphs.get_bubble_graph_settings(table).params
        ).figure
    raise ValueError(f"Unsupported graph family: {family}")


def render_layout_export(
    db: Session,
    executor: AnalysisExecutor,
    owner_id: int,
    layout_id: int,
    export_params: GraphExportParams,
) -> RenderedGraphExport:
    layout = get_layout(db, owner_id, layout_id)
    if layout is None:
        raise ValueError("Layout not found")
    tables = {
        t.id: t
        for t in db.query(DataTable).filter(DataTable.project_id == layout.project_id).all()
    }
    spec = layout.spec if isinstance(layout.spec, dict) else {}
    rows = int(spec.get("rows", 1))
    cols = int(spec.get("columns", 1))
    panels = spec.get("panels", []) or []

    specs: list[list[dict[str, Any] | None]] = [
        [None for _ in range(cols)] for _ in range(rows)
    ]
    for panel in panels:
        r = int(panel["row"])
        c = int(panel["col"])
        rs = int(panel.get("rowspan", 1))
        cs = int(panel.get("colspan", 1))
        cell: dict[str, Any] = {}
        if rs > 1:
            cell["rowspan"] = rs
        if cs > 1:
            cell["colspan"] = cs
        if str(panel.get("graph_family")) == "pie":
            cell["type"] = "domain"
        specs[r][c] = cell if cell else {}

    titles: list[str] = [""] * (rows * cols)
    for panel in panels:
        idx = int(panel["row"]) * cols + int(panel["col"])
        table = tables.get(int(panel["table_id"]))
        name = table.name if table is not None else f"Table {panel['table_id']}"
        titles[idx] = f"{name} ({panel['graph_family']})"

    fig = make_subplots(rows=rows, cols=cols, specs=specs, subplot_titles=titles)

    for panel in panels:
        table = tables.get(int(panel["table_id"]))
        if table is None:
            raise ValueError(f"Table {panel['table_id']} not found in this project.")
        family = str(panel["graph_family"])
        figure = _panel_figure(db, executor, table, family)
        pfig = go.Figure(data=figure.data, layout=figure.layout)
        for trace in pfig.data:
            fig.add_trace(
                trace,
                row=int(panel["row"]) + 1,
                col=int(panel["col"]) + 1,
            )

    combined = FigurePayload(
        data=[trace.to_plotly_json() for trace in fig.data],
        layout=fig.layout.to_plotly_json(),
    )
    return render_graph_export(
        combined,
        export_params,
        filename_stem=f"{layout.name}-layout",
    )