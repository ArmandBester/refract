from __future__ import annotations

from app.io.column_inference import infer_columns


def test_infer_columns_numeric_and_text() -> None:
    titles = ["X", "Label"]
    rows = [["1", "a"], ["2", "b"], ["3", "a"]]
    result = infer_columns(titles, rows)
    assert result[0]["is_numeric"] is True
    assert result[0]["non_null_count"] == 3
    assert result[0]["distinct_count"] == 3
    assert result[1]["is_numeric"] is False
    assert result[1]["distinct_count"] == 2


def test_infer_columns_empty_column() -> None:
    titles = ["A"]
    rows = [[None], [""], ["5"]]
    result = infer_columns(titles, rows)
    assert result[0]["is_numeric"] is True
    assert result[0]["non_null_count"] == 1
