from __future__ import annotations

import json


def _axis_key(prefix: str, index: int) -> str:
    return prefix if index == 1 else f"{prefix}{index}"


def assert_residual_plot_layout(plot, x_title: str, rows: int) -> None:
    """Check the shared residual plot layout, axes, and JSON safety."""
    assert plot.layout["showlegend"] is True
    assert plot.layout["template"] == {}
    left_bottom = (rows - 1) * 2 + 1
    right_bottom = left_bottom + 1
    assert plot.layout[_axis_key("xaxis", left_bottom)]["title"]["text"] == x_title
    assert plot.layout[_axis_key("xaxis", right_bottom)]["title"]["text"] == "Fitted value"
    for panel_index in range(rows):
        left_y = panel_index * 2 + 1
        right_y = left_y + 1
        assert plot.layout[_axis_key("yaxis", left_y)]["title"]["text"] == ("Standardized residual")
        assert "title" not in plot.layout[_axis_key("yaxis", right_y)]
    assert len(plot.layout["annotations"]) == 2 * rows
    json.dumps(plot.model_dump(), allow_nan=False)
