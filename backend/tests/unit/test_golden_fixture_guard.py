from __future__ import annotations

import importlib.util
from collections.abc import Callable
from pathlib import Path
from typing import cast


def _load_check() -> Callable[[Path], list[str]]:
    path = Path(__file__).resolve().parents[3] / "scripts" / "check_golden_fixtures.py"
    spec = importlib.util.spec_from_file_location("check_golden_fixtures", path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return cast(Callable[[Path], list[str]], module.check_golden_fixtures)


CHECK_FIXTURES = _load_check()


def _write_fixture(
    golden_dir: Path,
    *,
    expected: str | None = '{"cases": []}',
    csv_names: tuple[str, ...] = ("input.csv",),
) -> Path:
    fixture = golden_dir / "sample"
    fixture.mkdir()
    if expected is not None:
        (fixture / "expected.json").write_text(expected, encoding="utf-8")
    for csv_name in csv_names:
        (fixture / csv_name).write_text("X\n1\n", encoding="utf-8")
    return fixture


def test_valid_fixture_directory_passes(tmp_path: Path) -> None:
    _write_fixture(
        tmp_path,
        expected='{"cases": [{"input_file": "input.csv"}]}',
    )
    (tmp_path / "test_sample_golden.py").write_text(
        'from pathlib import Path\n\nGOLDEN_DIR = Path(__file__).parent / "sample"\n',
        encoding="utf-8",
    )

    assert CHECK_FIXTURES(tmp_path) == []


def test_missing_expected_json_fails(tmp_path: Path) -> None:
    _write_fixture(tmp_path, expected=None)

    assert CHECK_FIXTURES(tmp_path) == ["sample: missing expected.json"]


def test_missing_input_csv_fails(tmp_path: Path) -> None:
    _write_fixture(tmp_path, csv_names=())

    assert CHECK_FIXTURES(tmp_path) == ["sample: missing input CSV"]


def test_missing_expected_json_csv_reference_fails(tmp_path: Path) -> None:
    _write_fixture(
        tmp_path,
        expected='{"cases": [{"input_file": "missing.csv"}]}',
    )

    assert CHECK_FIXTURES(tmp_path) == ["sample: missing referenced CSV missing.csv"]


def test_missing_test_named_csv_fails(tmp_path: Path) -> None:
    _write_fixture(tmp_path)
    (tmp_path / "test_sample_golden.py").write_text(
        "from pathlib import Path\n\n"
        'GOLDEN_DIR = Path(__file__).parent / "sample"\n\n'
        "def test_sample() -> None:\n"
        '    load_table(GOLDEN_DIR, "named_missing.csv")\n',
        encoding="utf-8",
    )

    assert CHECK_FIXTURES(tmp_path) == [
        "test_sample_golden.py: missing CSV named_missing.csv in sample/"
    ]


def test_missing_fixture_directory_fails(tmp_path: Path) -> None:
    (tmp_path / "test_sample_golden.py").write_text(
        'from pathlib import Path\n\nGOLDEN_DIR = Path(__file__).parent / "missing"\n',
        encoding="utf-8",
    )

    assert CHECK_FIXTURES(tmp_path) == ["test_sample_golden.py: missing fixture directory missing/"]
