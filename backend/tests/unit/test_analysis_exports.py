from __future__ import annotations

import math

import pytest
from pydantic import ValidationError

from app.services.exports import (
    MAX_TABLE_COLUMNS,
    MAX_TABLE_ROWS,
    AnalysisTableExportRequest,
    render_table_export,
)


def test_table_export_formats_csv_cells_and_filename() -> None:
    request = AnalysisTableExportRequest(
        filename_stem="  MLR / residuals: #1  ",
        columns=["Pair", "Value", "Note", "Flag", "Empty"],
        rows=[
            [1, 2.5, 'a, "b"\nc', True, None],
            [2, -3, "=SUM(A1)", False, "+cmd"],
            ["text", 1e-7, "  -plain", False, "@x"],
        ],
    )
    rendered = render_table_export(request)
    assert rendered.media_type == "text/csv; charset=utf-8"
    assert rendered.filename == "MLR-residuals-1.csv"
    assert rendered.content.decode("utf-8") == (
        "Pair,Value,Note,Flag,Empty\r\n"
        '1,2.5,"a, ""b""\nc",true,\r\n'
        "2,-3,'=SUM(A1),false,'+cmd\r\n"
        "text,1e-07,'  -plain,false,'@x\r\n"
    )
    assert request.rows[0][0] == 1


def test_table_export_validation() -> None:
    with pytest.raises(ValidationError, match="Column headers must not be empty"):
        AnalysisTableExportRequest(filename_stem="x", columns=[""], rows=[])
    with pytest.raises(ValidationError, match="must not exceed 200"):
        AnalysisTableExportRequest(filename_stem="x", columns=["a" * 201], rows=[])
    with pytest.raises(ValidationError, match="Row 1 has 1 cells; expected 2"):
        AnalysisTableExportRequest(filename_stem="x", columns=["A", "B"], rows=[["1"]])
    with pytest.raises(ValidationError, match="Numeric cells must be finite"):
        AnalysisTableExportRequest(filename_stem="x", columns=["A"], rows=[[math.nan]])
    with pytest.raises(ValidationError):
        AnalysisTableExportRequest(
            filename_stem="x",
            columns=[str(index) for index in range(MAX_TABLE_COLUMNS + 1)],
            rows=[],
        )
    with pytest.raises(ValidationError):
        AnalysisTableExportRequest(
            filename_stem="x", columns=["A"], rows=[["1"]] * (MAX_TABLE_ROWS + 1)
        )
