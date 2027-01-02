from __future__ import annotations

from app.models import DataTable
from app.services.analysis_registry import ANALYSIS_SPECS
from app.services.saved_analyses import MAX_SAVED_ANALYSES, input_fingerprint

EXPECTED_KEYS = {
    "descriptive",
    "one-sample",
    "rout",
    "two-group",
    "multiple-t-tests",
    "one-way-anova",
    "tukey-hsd",
    "games-howell",
    "tamhane-t2",
    "dunnett",
    "kruskal-wallis",
    "friedman",
    "nemenyi",
    "dunn-posthoc",
    "two-way-anova",
    "n-way-anova",
    "n-way-anova-means",
    "n-way-anova-comparisons",
    "repeated-measures-anova",
    "repeated-measures-two-way-anova",
    "repeated-measures-simple-effects",
    "repeated-measures-posthoc",
    "repeated-measures-mixed-model",
    "nested",
    "simple-linear-regression",
    "deming-regression",
    "compare-slopes-intercepts",
    "multiple-linear-regression",
    "logistic-regression",
    "poisson-regression",
    "pca",
    "nonlinear-regression",
    "nonlinear-model-comparison",
    "nonlinear-parameter-comparison",
    "global-nonlinear-model-comparison",
    "trend-test",
    "newman-keuls",
    "fisher-lsd",
    "holm-sidak",
    "dunnett-t3",
    "contingency",
    "survival",
    "cox",
    "parts-of-whole",
    "roc",
    "bland-altman",
    "area-under-curve",
}


def _table() -> DataTable:
    return DataTable(
        id=1,
        project_id=1,
        name="Example",
        kind="column",
        columns=[
            {"title": "A", "role": "value", "group": None},
            {"title": "B", "role": "value", "group": None},
        ],
        rows=[["1", "3"], ["2", "4"]],
    )


def test_saved_analysis_registry_covers_all_analysis_keys() -> None:
    assert set(ANALYSIS_SPECS) == EXPECTED_KEYS
    assert MAX_SAVED_ANALYSES == 50
    for key, spec in ANALYSIS_SPECS.items():
        assert spec.key == key
        assert spec.label
        assert spec.params_model is not None
        assert callable(spec.run)


def test_input_fingerprint_tracks_only_analysis_inputs() -> None:
    table = _table()
    original = input_fingerprint(table, "descriptive", {})
    assert input_fingerprint(_table(), "descriptive", {}) == original

    table.name = "Renamed"
    assert input_fingerprint(table, "descriptive", {}) == original

    table.rows = [["1", "3"], ["2", "5"]]
    changed_row = input_fingerprint(table, "descriptive", {})
    assert changed_row != original

    table.columns = [
        {"title": "A", "role": "value", "group": None},
        {"title": "C", "role": "value", "group": None},
    ]
    assert input_fingerprint(table, "descriptive", {}) != changed_row


def test_input_fingerprint_ignores_unselected_columns_for_logistic_regression() -> None:
    table = DataTable(
        id=1,
        project_id=1,
        name="Three columns",
        kind="multiple_variables",
        columns=[
            {"title": "Outcome", "role": "value", "group": None},
            {"title": "Predictor", "role": "value", "group": None},
            {"title": "Unused", "role": "value", "group": None},
        ],
        rows=[["0", "3", "5"], ["1", "4", "6"]],
    )
    params = {
        "outcome_column": 0,
        "predictor_columns": [1],
        "reference_levels": [{"column_index": 0, "level": "0"}],
    }
    original = input_fingerprint(table, "logistic-regression", params)

    table.rows[0][2] = "500"
    assert input_fingerprint(table, "logistic-regression", params) == original

    table.rows[0][1] = "300"
    assert input_fingerprint(table, "logistic-regression", params) != original


def test_input_fingerprint_ignores_unselected_columns_for_pca() -> None:
    table = DataTable(
        id=1,
        project_id=1,
        name="Three columns",
        kind="multiple_variables",
        columns=[
            {"title": "A", "role": "value", "group": None},
            {"title": "B", "role": "value", "group": None},
            {"title": "Unused", "role": "value", "group": None},
        ],
        rows=[["1", "3", "5"], ["2", "4", "6"]],
    )
    params = {"column_indices": [0, 1]}
    original = input_fingerprint(table, "pca", params)

    table.rows[0][2] = "500"
    assert input_fingerprint(table, "pca", params) == original

    table.columns[2] = {"title": "Renamed", "role": "value", "group": None}
    assert input_fingerprint(table, "pca", params) == original

    table.rows[0][1] = "300"
    assert input_fingerprint(table, "pca", params) != original


def test_input_fingerprint_ignores_unselected_columns_for_n_way_anova() -> None:
    table = DataTable(
        id=1,
        project_id=1,
        name="Three columns",
        kind="multiple_variables",
        columns=[
            {"title": "Y", "role": "value", "group": None},
            {"title": "A", "role": "value", "group": None},
            {"title": "B", "role": "value", "group": None},
            {"title": "Unused", "role": "value", "group": None},
        ],
        rows=[["1", "a", "b", "5"], ["2", "a", "b", "6"]],
    )
    params = {"response_column": 0, "factor_columns": [1, 2], "margins": [[0], [0, 1]]}
    for analysis_key in ("n-way-anova", "n-way-anova-means", "n-way-anova-comparisons"):
        original = input_fingerprint(table, analysis_key, params)

        table.rows[0][3] = "500"
        assert input_fingerprint(table, analysis_key, params) == original

        table.columns[3] = {"title": "Renamed", "role": "value", "group": None}
        assert input_fingerprint(table, analysis_key, params) == original

        table.rows[0][1] = "changed"
        assert input_fingerprint(table, analysis_key, params) != original
        table.rows[0][1] = "a"


def test_input_fingerprint_ignores_unrelated_column_for_two_group() -> None:
    table = DataTable(
        id=1,
        project_id=1,
        name="Three columns",
        kind="column",
        columns=[
            {"title": "A", "role": "value", "group": None},
            {"title": "B", "role": "value", "group": None},
            {"title": "C", "role": "value", "group": None},
        ],
        rows=[["1", "3", "5"], ["2", "4", "6"]],
    )
    params = {"group_a": 0, "group_b": 1}
    original = input_fingerprint(table, "two-group", params)

    table.rows[0][2] = "500"
    assert input_fingerprint(table, "two-group", params) == original

    table.rows[0][1] = "300"
    assert input_fingerprint(table, "two-group", params) != original


def test_input_fingerprint_ignores_unselected_grouped_columns() -> None:
    grouped = DataTable(
        id=1,
        project_id=1,
        name="Grouped",
        kind="grouped",
        columns=[
            {"title": "R1", "role": "value", "group": "Control"},
            {"title": "R2", "role": "value", "group": "Control"},
            {"title": "R1", "role": "value", "group": "Treated"},
            {"title": "R1", "role": "value", "group": "Other"},
        ],
        rows=[["1", "2", "4", "7"], ["3", "4", "6", "9"]],
    )
    params = {"group_a": 0, "group_b": 1}
    original = input_fingerprint(grouped, "two-group", params)

    grouped.rows[0][3] = "700"
    assert input_fingerprint(grouped, "two-group", params) == original

    grouped.rows[0][2] = "400"
    assert input_fingerprint(grouped, "two-group", params) != original
