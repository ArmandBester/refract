from __future__ import annotations

from pathlib import Path

import pytest

from tests.unit.golden_guard_support import load_guard_check

CHECK_LOADERS = load_guard_check(
    "check_golden_shared_loaders.py",
    "check_golden_shared_loaders",
)


def test_missing_golden_directory_fails(tmp_path: Path) -> None:
    missing = tmp_path / "missing"

    assert CHECK_LOADERS(missing) == [f"golden directory not found: {missing}"]


def test_empty_golden_test_set_fails(tmp_path: Path) -> None:
    (tmp_path / "golden_checks.py").write_text("import csv\n", encoding="utf-8")

    assert CHECK_LOADERS(tmp_path) == [f"golden test set is empty: {tmp_path}"]


def test_nested_python_file_fails(tmp_path: Path) -> None:
    nested = tmp_path / "sub" / "test_nested.py"
    nested.parent.mkdir()
    nested.write_text("value = 1\n", encoding="utf-8")

    assert CHECK_LOADERS(tmp_path) == ["sub/test_nested.py: nested Python file not allowed"]


def test_unreadable_python_file_fails(tmp_path: Path) -> None:
    (tmp_path / "test_bad.py").write_bytes(b"\xff")

    violations = CHECK_LOADERS(tmp_path)

    assert len(violations) == 1
    assert violations[0].startswith("test_bad.py: cannot read Python file: ")


def test_invalid_python_file_fails(tmp_path: Path) -> None:
    (tmp_path / "test_bad.py").write_text("def broken(:\n", encoding="utf-8")

    violations = CHECK_LOADERS(tmp_path)

    assert len(violations) == 1
    assert violations[0].startswith("test_bad.py: invalid Python: line 1")


def test_subprocess_import_fails(tmp_path: Path) -> None:
    (tmp_path / "test_bad.py").write_text("import subprocess\n", encoding="utf-8")

    assert CHECK_LOADERS(tmp_path) == ["test_bad.py:1: blocked import subprocess"]


def test_subprocess_from_import_fails(tmp_path: Path) -> None:
    (tmp_path / "test_bad.py").write_text("from subprocess import run\n", encoding="utf-8")

    assert CHECK_LOADERS(tmp_path) == ["test_bad.py:1: blocked import subprocess"]


@pytest.mark.parametrize(
    ("statement", "module"),
    [("import rpy2", "rpy2"), ("from rpy2.robjects import r", "rpy2.robjects")],
)
def test_rpy2_import_fails(tmp_path: Path, statement: str, module: str) -> None:
    (tmp_path / "test_bad.py").write_text(f"{statement}\n", encoding="utf-8")

    assert CHECK_LOADERS(tmp_path) == [f"test_bad.py:1: blocked import {module}"]


def test_os_system_call_fails(tmp_path: Path) -> None:
    (tmp_path / "test_bad.py").write_text(
        'import os\n\ndef test_bad() -> None:\n    os.system("Rscript generate.R")\n',
        encoding="utf-8",
    )

    assert CHECK_LOADERS(tmp_path) == ["test_bad.py:4: blocked subprocess call system"]


def test_getattr_process_call_fails(tmp_path: Path) -> None:
    (tmp_path / "test_bad.py").write_text(
        'import os\n\ndef test_bad() -> None:\n    getattr(os, "system")("Rscript generate.R")\n',
        encoding="utf-8",
    )

    assert CHECK_LOADERS(tmp_path) == ["test_bad.py:4: blocked subprocess call system"]


def test_process_name_import_fails(tmp_path: Path) -> None:
    (tmp_path / "test_bad.py").write_text("from os import system\n", encoding="utf-8")

    assert CHECK_LOADERS(tmp_path) == ["test_bad.py:1: blocked process import system"]


def test_shared_loader_usage_passes(tmp_path: Path) -> None:
    (tmp_path / "golden_checks.py").write_text("import csv\n", encoding="utf-8")
    (tmp_path / "test_ok.py").write_text(
        "from tests.golden.golden_checks import load_expected, load_json, load_table\n\n"
        "def test_ok(directory) -> None:\n"
        "    load_expected(directory)\n"
        '    load_json(directory, "parallel_normals.json")\n'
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

    assert CHECK_LOADERS(tmp_path) == ["test_bad.py:4: direct fixture read read_text"]


def test_direct_csv_file_read_fails(tmp_path: Path) -> None:
    (tmp_path / "test_bad.py").write_text(
        "from pathlib import Path\n\n"
        "def test_bad(directory: Path) -> None:\n"
        '    with (directory / "input.csv").open() as handle:\n'
        "        handle.read()\n",
        encoding="utf-8",
    )

    assert CHECK_LOADERS(tmp_path) == ["test_bad.py:4: direct fixture read open"]


def test_direct_other_fixture_read_fails(tmp_path: Path) -> None:
    (tmp_path / "test_bad.py").write_text(
        "import json\n"
        "from pathlib import Path\n\n"
        "def test_bad(directory: Path) -> None:\n"
        '    json.loads((directory / "parallel_normals.json").read_text())\n',
        encoding="utf-8",
    )

    assert CHECK_LOADERS(tmp_path) == ["test_bad.py:5: direct fixture read read_text"]


@pytest.mark.parametrize(
    ("expression", "name"),
    [
        ('pd.read_parquet(directory / "input.parquet")', "read_parquet"),
        ('np.fromfile(directory / "input.bin")', "fromfile"),
        ('np.loadmat(directory / "input.mat")', "loadmat"),
    ],
)
def test_more_direct_fixture_reads_fail(tmp_path: Path, expression: str, name: str) -> None:
    (tmp_path / "test_bad.py").write_text(
        f"def test_bad(directory) -> None:\n    {expression}\n",
        encoding="utf-8",
    )

    assert CHECK_LOADERS(tmp_path) == [f"test_bad.py:2: direct fixture read {name}"]


def test_direct_reader_import_fails(tmp_path: Path) -> None:
    (tmp_path / "test_bad.py").write_text(
        "from json import load as read_fixture\n", encoding="utf-8"
    )

    assert CHECK_LOADERS(tmp_path) == ["test_bad.py:1: direct fixture read load"]


def test_helper_alias_read_reference_fails(tmp_path: Path) -> None:
    (tmp_path / "test_bad.py").write_text(
        "from pathlib import Path\n\n"
        "def test_bad(directory: Path) -> None:\n"
        "    reader = Path.read_text\n"
        '    reader(directory / "expected.json")\n',
        encoding="utf-8",
    )

    assert CHECK_LOADERS(tmp_path) == ["test_bad.py:4: direct fixture read read_text"]


def test_getattr_reader_helper_fails(tmp_path: Path) -> None:
    (tmp_path / "test_bad.py").write_text(
        "from pathlib import Path\n\n"
        "def test_bad(directory: Path) -> None:\n"
        '    getattr(Path, "read_text")(directory / "expected.json")\n',
        encoding="utf-8",
    )

    assert CHECK_LOADERS(tmp_path) == ["test_bad.py:4: direct fixture read read_text"]


def test_direct_csv_import_fails(tmp_path: Path) -> None:
    (tmp_path / "test_bad.py").write_text("import csv\n", encoding="utf-8")

    assert CHECK_LOADERS(tmp_path) == ["test_bad.py:1: import csv"]


def test_named_exemption_allows_direct_read(tmp_path: Path) -> None:
    (tmp_path / "test_bad.py").write_text(
        "from pathlib import Path\n\n"
        "def test_bad(directory: Path) -> None:\n"
        '    (directory / "expected.json").read_text(encoding="utf-8")\n',
        encoding="utf-8",
    )
    exemptions = {("test_bad.py", "read_text"): "Reads a non-fixture output file"}

    assert CHECK_LOADERS(tmp_path, exemptions) == []


def test_stale_exemption_fails(tmp_path: Path) -> None:
    (tmp_path / "test_bad.py").write_text("value = 1\n", encoding="utf-8")
    exemptions = {("test_bad.py", "read_text"): "No longer needed"}

    assert CHECK_LOADERS(tmp_path, exemptions) == [
        "test_bad.py: stale exemption for direct read read_text"
    ]
