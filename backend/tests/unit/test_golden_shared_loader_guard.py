from __future__ import annotations

from pathlib import Path

from tests.unit.golden_guard_support import load_guard_check

CHECK_LOADERS = load_guard_check(
    "check_golden_shared_loaders.py",
    "check_golden_shared_loaders",
)


def test_shared_loader_usage_passes(tmp_path: Path) -> None:
    (tmp_path / "golden_checks.py").write_text("import csv\n", encoding="utf-8")
    (tmp_path / "test_ok.py").write_text(
        "from tests.golden.golden_checks import load_expected, load_table\n\n"
        "def test_ok(directory) -> None:\n"
        "    load_expected(directory)\n"
        '    load_table(directory, "input.csv")\n',
        encoding="utf-8",
    )

    assert CHECK_LOADERS(tmp_path) == []


def test_direct_expected_json_read_fails(tmp_path: Path) -> None:
    (tmp_path / "test_bad.py").write_text(
        "from pathlib import Path\n\n"
        "def test_bad(directory: Path) -> None:\n"
        '    (directory / "expected.json").read_text(encoding="utf-8")\n',
        encoding="utf-8",
    )

    assert CHECK_LOADERS(tmp_path) == ["test_bad.py:4: direct fixture read"]


def test_direct_csv_file_read_fails(tmp_path: Path) -> None:
    (tmp_path / "test_bad.py").write_text(
        "from pathlib import Path\n\n"
        "def test_bad(directory: Path) -> None:\n"
        '    with (directory / "input.csv").open() as handle:\n'
        "        handle.read()\n",
        encoding="utf-8",
    )

    assert CHECK_LOADERS(tmp_path) == ["test_bad.py:4: direct fixture read"]


def test_direct_other_fixture_read_fails(tmp_path: Path) -> None:
    (tmp_path / "test_bad.py").write_text(
        "import json\n"
        "from pathlib import Path\n\n"
        "def test_bad(directory: Path) -> None:\n"
        '    json.loads((directory / "parallel_normals.json").read_text())\n',
        encoding="utf-8",
    )

    assert CHECK_LOADERS(tmp_path) == ["test_bad.py:5: direct fixture read"]


def test_direct_csv_import_fails(tmp_path: Path) -> None:
    (tmp_path / "test_bad.py").write_text(
        "import csv\n\ndef test_bad(handle) -> None:\n    list(csv.reader(handle))\n",
        encoding="utf-8",
    )

    assert CHECK_LOADERS(tmp_path) == ["test_bad.py:1: import csv"]
