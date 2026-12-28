from __future__ import annotations

import json
import math
from typing import Any


def _axis_key(prefix: str, index: int) -> str:
    return prefix if index == 1 else f"{prefix}{index}"


def assert_close(actual: float, expected: float, *, label: str, atol: float = 1e-4) -> None:
    assert math.isclose(actual, expected, rel_tol=1e-4, abs_tol=atol), (
        f"{label}: expected {expected!r}, got {actual!r}"
    )


def assert_order_trace(trace: Any, want_order: Any, *, atol: float = 1e-3) -> None:
    """Check residual-order trace values against R order positions and values."""
    assert len(trace["x"]) == len(want_order)
    for index, want in enumerate(want_order):
        assert trace["x"][index] == want["order"]
        assert_close(
            trace["y"][index],
            want["standardized_residual"],
            label=f"order.y[{index}]",
            atol=atol,
        )


def assert_qq_trace(trace: Any, want_qq: Any, *, atol: float = 1e-3) -> None:
    """Check normal Q-Q trace values against R qnorm(ppoints) coordinates."""
    assert len(trace["x"]) == len(want_qq)
    for index, want in enumerate(want_qq):
        assert_close(
            trace["x"][index],
            want["theoretical"],
            label=f"qq.x[{index}]",
            atol=1e-9,
        )
        assert_close(
            trace["y"][index],
            want["standardized_residual"],
            label=f"qq.y[{index}]",
            atol=atol,
        )


def assert_residual_plot_layout(plot: Any, x_title: str, blocks: int) -> None:
    """Check the shared four-panel residual layout, axes, and JSON safety."""
    assert plot.layout["showlegend"] is True
    assert plot.layout["template"] == {}
    x_titles = (
        x_title,
        "Fitted value",
        "Observation<br>order",
        "Theoretical<br>normal quantile",
    )
    for block_index in range(blocks):
        first_axis = block_index * 4 + 1
        for offset in range(4):
            axis = first_axis + offset
            x_key = _axis_key("xaxis", axis)
            y_key = _axis_key("yaxis", axis)
            assert plot.layout[x_key]["title"]["text"] == x_titles[offset]
            if offset % 2 == 0:
                assert plot.layout[y_key]["title"]["text"] == "Standardized residual"
            else:
                assert "title" not in plot.layout[y_key]
                assert plot.layout[y_key]["showticklabels"] is False
                left_axis = axis - 1
                assert plot.layout[y_key]["matches"] == ("y" if left_axis == 1 else f"y{left_axis}")
    assert len(plot.layout["annotations"]) == 4 * blocks
    json.dumps(plot.model_dump(), allow_nan=False)
