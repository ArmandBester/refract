from __future__ import annotations

from pathlib import Path

from tests.unit.golden_guard_support import load_guard_check

CHECK_FIXTURES = load_guard_check(
    "check_golden_fixtures.py",
    "check_golden_fixtures",
)


def _write_fixture(
    golden_dir: Path,
    *,
    expected: str | None = '{"cases": []}',
    csv_names: tuple[str, ...] = ("input.csv",),
) -> None:
    fixture = golden_dir / "sample"
    fixture.mkdir()
    if expected is not None:
        (fixture / "expected.json").write_text(expected, encoding="utf-8")
    for csv_name in csv_names:
        (fixture / csv_name).write_text("X\n1\n", encoding="utf-8")


def test_valid_fixture_directory_passes(tmp_path: Path) -> None:
    _write_fixture(
        tmp_path,
        expected='{"cases": [{"input_file": "input.csv"}]}',
    )
    (tmp_path / "sample" / "parallel_normals.json").write_text('{"values": []}', encoding="utf-8")
    (tmp_path / "test_sample_golden.py").write_text(
        "from pathlib import Path\n\n"
        'GOLDEN_DIR = Path(__file__).parent / "sample"\n\n'
        "def test_sample() -> None:\n"
        '    load_json(GOLDEN_DIR, "parallel_normals.json")\n',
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
        "test_sample_golden.py: missing fixture named_missing.csv in sample/"
    ]


def test_missing_test_named_json_fails(tmp_path: Path) -> None:
    _write_fixture(tmp_path)
    (tmp_path / "test_sample_golden.py").write_text(
        "from pathlib import Path\n\n"
        'GOLDEN_DIR = Path(__file__).parent / "sample"\n\n'
        "def test_sample() -> None:\n"
        '    load_json(GOLDEN_DIR, "parallel_normals.json")\n',
        encoding="utf-8",
    )

    assert CHECK_FIXTURES(tmp_path) == [
        "test_sample_golden.py: missing fixture parallel_normals.json in sample/"
    ]


def test_missing_fixture_directory_fails(tmp_path: Path) -> None:
    (tmp_path / "test_sample_golden.py").write_text(
        'from pathlib import Path\n\nGOLDEN_DIR = Path(__file__).parent / "missing"\n',
        encoding="utf-8",
    )

    assert CHECK_FIXTURES(tmp_path) == ["test_sample_golden.py: missing fixture directory missing/"]
