"""Plotly figure builder for area-under-the-curve graphs."""

from __future__ import annotations

import plotly.graph_objects as go

from app.graphs.auc_models import AucGraphParams, AucGraphResult
from app.graphs.common import continuous_layout, escape_text, serialize_figure
from app.stats.area_under_curve_models import AreaUnderCurveResult, AreaUnderCurveYResult

__all__ = ["compute_auc_graph"]

_BASELINE_COLOR = "#9aa5b1"
_RANGE_COLOR = "#f59e0b"
_CURVE_COLORS = ["#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd"]


def compute_auc_graph(analysis: AreaUnderCurveResult, params: AucGraphParams) -> AucGraphResult:
    style = params.style
    baseline = params.analysis.baseline
    notes: list[str] = []
    figure = go.Figure()

    curves: list[tuple[AreaUnderCurveYResult, list[float], list[float]]] = []
    for y_res in analysis.y_results:
        points = list(y_res.points)
        if not points:
            continue
        order = sorted(range(len(points)), key=lambda i: points[i][0])
        xs = [points[i][0] for i in order]
        ys = [points[i][1] for i in order]
        curves.append((y_res, xs, ys))

    show_legend = len(curves) > 1
    for index, (y_res, xs, ys) in enumerate(curves):
        figure.add_trace(
            go.Scatter(
                x=xs,
                y=ys,
                mode="lines",
                name=y_res.title,
                showlegend=show_legend,
                line={
                    "color": _CURVE_COLORS[index % len(_CURVE_COLORS)],
                    "width": style.line_width,
                },
            )
        )

    if curves:
        _, xs, ys = curves[0]
        poly_x = xs + [xs[-1], xs[0]]
        poly_y = ys + [baseline, baseline]
        figure.add_trace(
            go.Scatter(
                x=poly_x,
                y=poly_y,
                mode="lines",
                fill="toself",
                fillcolor=style.fill_color,
                line={"width": 0},
                showlegend=False,
                hoverinfo="skip",
            )
        )
    else:
        notes.append("The AUC analysis has no paired points, so the graph has no curve.")

    if params.show_baseline:
        all_xs = [x for _, xs, _ in curves for x in xs]
        x_min = min(all_xs, default=0.0)
        x_max = max(all_xs, default=1.0)
        figure.add_trace(
            go.Scatter(
                x=[x_min, x_max],
                y=[baseline, baseline],
                mode="lines",
                name="Baseline",
                showlegend=False,
                hoverinfo="skip",
                line={"color": _BASELINE_COLOR, "width": 1.0, "dash": "dash"},
            )
        )

    if params.show_range:
        if params.analysis.x_from is not None:
            figure.add_vline(x=params.analysis.x_from, line={"color": _RANGE_COLOR, "dash": "dot"})
        if params.analysis.x_to is not None:
            figure.add_vline(x=params.analysis.x_to, line={"color": _RANGE_COLOR, "dash": "dot"})

    layout = continuous_layout(style)
    layout["xaxis"]["title"] = {"text": escape_text(style.x_axis_title)}
    layout["yaxis"]["title"] = {"text": escape_text(style.y_axis_title)}

    y_result: AreaUnderCurveYResult | None = curves[0][0] if curves else None
    if params.show_auc_annotation and y_result is not None:
        annotation = f"AUC = {y_result.auc:.4g}"
        if y_result.auc_ci_lower is not None and y_result.auc_ci_upper is not None:
            annotation += f" (CI {y_result.auc_ci_lower:.4g} to {y_result.auc_ci_upper:.4g})"
        layout["annotations"] = [
            {
                "text": escape_text(annotation),
                "xref": "paper",
                "yref": "paper",
                "x": 0.98,
                "y": 0.98,
                "xanchor": "right",
                "yanchor": "top",
                "showarrow": False,
                "font": {"size": style.font_size},
            }
        ]

    payload = serialize_figure(figure, layout)
    return AucGraphResult(
        table_id=analysis.table_id,
        table_name=analysis.table_name,
        kind=analysis.kind,
        params=params,
        figure=payload,
        auc=y_result.auc if y_result is not None else None,
        auc_ci_lower=y_result.auc_ci_lower if y_result is not None else None,
        auc_ci_upper=y_result.auc_ci_upper if y_result is not None else None,
        notes=notes,
    )