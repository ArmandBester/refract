from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from app.graphs.survival import compute_survival_graph
from app.graphs.survival_models import SurvivalGraphParams
from app.stats.survival import (
    SurvivalColumn,
    SurvivalInput,
    SurvivalParams,
    compute_survival,
)
from tests.golden.golden_checks import assert_close_sequence

GOLDEN_DIR = Path(__file__).parent / "survival"


def _load_table(file_name: str) -> tuple[list[str], list[list[str | None]]]:
    with (GOLDEN_DIR / file_name).open(newline="", encoding="utf-8") as handle:
        rows = list(csv.reader(handle))
    header = rows[0]
    body: list[list[str | None]] = []
    for row in rows[1:]:
        body.append([cell if cell != "" else None for cell in row])
    return header, body


def _input(file_name: str) -> SurvivalInput:
    header, rows = _load_table(file_name)
    roles = ["time", "event", "group"]
    columns = [SurvivalColumn(title=title, role=roles[index]) for index, title in enumerate(header)]
    return SurvivalInput(
        table_id=90,
        table_name="Survival golden data",
        kind="survival",
        columns=columns,
        rows=rows,
    )


def _curve_trace(figure_data: list[dict[str, Any]], group: str) -> dict[str, Any]:
    for trace in figure_data:
        if trace.get("showlegend") is True and trace.get("name") == group:
            return trace
    raise AssertionError(f"missing curve trace for {group}")


def _censor_trace(figure_data: list[dict[str, Any]], group: str) -> dict[str, Any] | None:
    for trace in figure_data:
        if trace.get("showlegend") is False and trace.get("name") == f"{group} censored":
            return trace
    return None


def _segments(xs: list[Any], ys: list[Any]) -> list[tuple[float, float, float, float]]:
    segments: list[tuple[float, float, float, float]] = []
    index = 0
    while index < len(xs):
        assert ys[index] is not None
        assert xs[index] is not None
        segments.append(
            (float(xs[index]), float(ys[index]), float(xs[index + 1]), float(ys[index + 1]))
        )
        index += 2
        if index < len(xs):
            assert xs[index] is None and ys[index] is None
            index += 1
    return segments


def test_survival_graph_step_and_censor_marks_match_r_golden() -> None:
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    assert len(expected["cases"]) >= 10
    tick = SurvivalGraphParams().style.censor_tick_size

    for case in expected["cases"]:
        label = case["name"]
        analysis = compute_survival(_input(case["input_file"]), SurvivalParams(**case["params"]))
        params = SurvivalGraphParams()
        result = compute_survival_graph(analysis, params)
        assert result.table_id == 90
        assert result.table_name == "Survival golden data"
        assert result.kind == "survival"
        assert result.params == params
        assert result.groups == [curve["group"] for curve in case["curves"]]
        assert result.figure.layout["yaxis"]["range"] == [0.0, 1.02]
        assert result.figure.layout["xaxis"]["rangemode"] == "tozero"
        json.dumps(result.model_dump(), allow_nan=False)

        for curve in case["curves"]:
            group = curve["group"]
            prefix = f"{label}.{group}"
            want_x: list[float] = []
            want_y: list[float] = []
            previous = 1.0
            for point in curve["points"]:
                want_x.extend([point["time"], point["time"]])
                want_y.extend([previous, point["survival"]])
                previous = point["survival"]
            trace = _curve_trace(result.figure.data, group)
            assert_close_sequence(
                trace["x"], want_x, label=f"{prefix}: step x", rtol=1e-6, atol=1e-12
            )
            assert_close_sequence(
                trace["y"], want_y, label=f"{prefix}: step y", rtol=1e-6, atol=1e-12
            )

            want_marks: list[tuple[float, float, float, float]] = []
            for point in curve["points"]:
                if point["censored"] == 0:
                    continue
                low = max(0.0, point["survival"] - tick)
                high = min(1.0, point["survival"] + tick)
                want_marks.append((point["time"], low, point["time"], high))
            censor_trace = _censor_trace(result.figure.data, group)
            if want_marks:
                assert censor_trace is not None, f"{prefix}: censor trace missing"
                actual_marks = _segments(censor_trace["x"], censor_trace["y"])
                assert len(actual_marks) == len(want_marks), f"{prefix}: censor mark count"
                for actual, want in zip(actual_marks, want_marks, strict=True):
                    assert_close_sequence(
                        actual, want, label=f"{prefix}: censor mark", rtol=1e-6, atol=1e-12
                    )
            else:
                assert censor_trace is None, f"{prefix}: unexpected censor trace"
