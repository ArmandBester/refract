from __future__ import annotations

from app.models import DataTable
from app.services.analysis_registry import ANALYSIS_SPECS
from app.services.saved_analyses import MAX_SAVED_ANALYSES, table_fingerprint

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
    "repeated-measures-anova",
    "repeated-measures-two-way-anova",
    "repeated-measures-simple-effects",
    "repeated-measures-posthoc",
    "repeated-measures-mixed-model",
    "simple-linear-regression",
    "multiple-linear-regression",
    "nonlinear-regression",
    "nonlinear-model-comparison",
    "global-nonlinear-model-comparison",
    "trend-test",
    "newman-keuls",
    "fisher-lsd",
    "holm-sidak",
    "dunnett-t3",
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


def test_table_fingerprint_tracks_data_and_columns_not_name() -> None:
    table = _table()
    original = table_fingerprint(table)
    assert table_fingerprint(_table()) == original

    table.name = "Renamed"
    assert table_fingerprint(table) == original

    table.rows = [["1", "3"], ["2", "5"]]
    changed_row = table_fingerprint(table)
    assert changed_row != original

    table.columns = [
        {"title": "A", "role": "value", "group": None},
        {"title": "C", "role": "value", "group": None},
    ]
    assert table_fingerprint(table) != changed_row
