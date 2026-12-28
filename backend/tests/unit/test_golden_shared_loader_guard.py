from __future__ import annotations

import importlib.util
from collections.abc import Callable
from pathlib import Path
from typing import cast


def _load_check() -> Callable[[Path], list[str]]:
    path = Path(__file__).resolve().parents[3] / "scripts" / "check_golden_shared_loaders.py"
    spec = importlib.util.spec_from_file_location(
        "check_golden_shared_loaders",
        path,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return cast(Callable[[Path], list[str]], module.check_golden_shared_loaders)


CHECK_LOADERS = _load_check()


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

    assert CHECK_LOADERS(tmp_path) == ["test_bad.py: direct read of expected.json"]


def test_direct_csv_file_read_fails(tmp_path: Path) -> None:
    (tmp_path / "test_bad.py").write_text(
        "from pathlib import Path\n\n"
        "def test_bad(directory: Path) -> None:\n"
        '    with (directory / "input.csv").open() as handle:\n'
        "        handle.read()\n",
        encoding="utf-8",
    )

    assert CHECK_LOADERS(tmp_path) == ["test_bad.py: direct read of a CSV file"]


def test_direct_csv_import_and_reader_fail(tmp_path: Path) -> None:
    (tmp_path / "test_bad.py").write_text(
        "import csv\n\ndef test_bad(handle) -> None:\n    list(csv.reader(handle))\n",
        encoding="utf-8",
    )

    assert CHECK_LOADERS(tmp_path) == [
        "test_bad.py:1: import csv",
        "test_bad.py: direct use of the csv module",
    ]
