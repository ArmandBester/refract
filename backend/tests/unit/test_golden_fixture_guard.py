from __future__ import annotations

from pathlib import Path

import pytest

from tests.unit.golden_guard_support import load_guard_check

CHECK_FIXTURES = load_guard_check(
    "check_golden_fixtures.py",
    "check_golden_fixtures",
)


def _write_test_file(
    tmp_path: Path,
    body: str,
    *,
    test_name: str = "test_sample_golden.py",
    fixture_name: str = "sample",
) -> None:
    lines = "\n".join(f"    {line}" for line in body.splitlines())
    (tmp_path / test_name).write_text(
        "from pathlib import Path\n\n"
        f'GOLDEN_DIR = Path(__file__).parent / "{fixture_name}"\n\n'
        "def test_sample() -> None:\n"
        f"{lines}\n",
        encoding="utf-8",
    )


def _write_generator(golden_dir: Path, *input_names: str) -> None:
    lines = "".join(f'read.csv("{name}")\n' for name in input_names)
    (golden_dir / "sample" / "generate.R").write_text(lines, encoding="utf-8")


def _write_fixture(
    golden_dir: Path,
    *,
    fixture_name: str = "sample",
    test_name: str = "test_sample_golden.py",
    expected: str | None = '{"cases": [{"name": "default", "input_file": "input.csv"}]}',
) -> None:
    fixture = golden_dir / fixture_name
    fixture.mkdir()
    if expected is not None:
        (fixture / "expected.json").write_text(expected, encoding="utf-8")
    (fixture / "generate.R").write_text('read.csv("input.csv")\n', encoding="utf-8")
    (fixture / "input.csv").write_text("X\n1\n", encoding="utf-8")
    _write_test_file(
        golden_dir,
        "load_table(GOLDEN_DIR)",
        test_name=test_name,
        fixture_name=fixture_name,
    )


def test_missing_golden_directory_fails(tmp_path: Path) -> None:
    missing = tmp_path / "missing"

    assert CHECK_FIXTURES(missing) == [f"golden directory not found: {missing}"]


def test_empty_golden_test_set_fails(tmp_path: Path) -> None:
    (tmp_path / "helpers.py").write_text("value = 1\n", encoding="utf-8")

    assert CHECK_FIXTURES(tmp_path) == [f"golden test set is empty: {tmp_path}"]


def test_unreadable_python_file_fails(tmp_path: Path) -> None:
    (tmp_path / "test_bad.py").write_bytes(b"\xff")

    violations = CHECK_FIXTURES(tmp_path)

    assert len(violations) == 1
    assert violations[0].startswith("test_bad.py: cannot read Python file: ")


def test_invalid_python_file_fails(tmp_path: Path) -> None:
    (tmp_path / "test_bad.py").write_text("def broken(:\n", encoding="utf-8")

    violations = CHECK_FIXTURES(tmp_path)

    assert len(violations) == 1
    assert violations[0].startswith("test_bad.py: invalid Python: line 1")


def test_valid_fixture_directory_passes(tmp_path: Path) -> None:
    _write_fixture(
        tmp_path,
        expected='{"cases": [{"input_file": "input.csv"}]}',
    )
    (tmp_path / "sample" / "parallel_normals.json").write_text('{"values": []}', encoding="utf-8")
    _write_test_file(tmp_path, 'load_json(GOLDEN_DIR, "parallel_normals.json")')

    assert CHECK_FIXTURES(tmp_path) == []


def test_missing_expected_json_fails(tmp_path: Path) -> None:
    _write_fixture(tmp_path, expected=None)

    assert CHECK_FIXTURES(tmp_path) == ["sample: missing expected.json"]


def test_missing_input_csv_fails(tmp_path: Path) -> None:
    _write_fixture(tmp_path, expected='{"cases": [{"name": "default"}]}')
    (tmp_path / "sample" / "input.csv").unlink()

    assert CHECK_FIXTURES(tmp_path) == [
        "sample: generate.R reads missing input input.csv",
        "sample: missing input CSV",
    ]


def test_missing_generate_r_fails(tmp_path: Path) -> None:
    _write_fixture(tmp_path)
    (tmp_path / "sample" / "generate.R").unlink()

    assert CHECK_FIXTURES(tmp_path) == ["sample: missing generate.R"]


@pytest.mark.parametrize("content", ["", "  \n"])
def test_blank_generate_r_fails(tmp_path: Path, content: str) -> None:
    _write_fixture(tmp_path)
    (tmp_path / "sample" / "generate.R").write_text(content, encoding="utf-8")

    assert CHECK_FIXTURES(tmp_path) == ["sample/generate.R: file is empty"]


def test_generator_existing_input_passes(tmp_path: Path) -> None:
    _write_fixture(tmp_path)
    (tmp_path / "sample" / "generate.R").write_text(
        'rows <- read.csv(file.path(out_dir, "input.csv"))\n'
        "# Ignore a comment reference to missing.csv\n",
        encoding="utf-8",
    )

    assert CHECK_FIXTURES(tmp_path) == []


def test_generator_missing_input_fails(tmp_path: Path) -> None:
    _write_fixture(tmp_path)
    _write_generator(tmp_path, "input.csv", "missing.csv")

    assert CHECK_FIXTURES(tmp_path) == ["sample: generate.R reads missing input missing.csv"]


def test_generator_outside_fixture_input_fails(tmp_path: Path) -> None:
    _write_fixture(tmp_path)
    _write_generator(tmp_path, "input.csv", "other/input.csv")

    assert CHECK_FIXTURES(tmp_path) == [
        "sample: generate.R reads input outside fixture directory: other/input.csv"
    ]


def test_csv_not_read_by_generator_fails(tmp_path: Path) -> None:
    _write_fixture(tmp_path)
    (tmp_path / "sample" / "extra.csv").write_text("X\n1\n", encoding="utf-8")
    _write_test_file(tmp_path, 'load_table(GOLDEN_DIR, "extra.csv")')

    assert CHECK_FIXTURES(tmp_path) == ["sample: CSV extra.csv is not read by generate.R"]


@pytest.mark.parametrize("reference", ["missing.csv", "missing.json"])
def test_missing_expected_json_fixture_reference_fails(tmp_path: Path, reference: str) -> None:
    _write_fixture(
        tmp_path,
        expected=f'{{"cases": [{{"input_file": "{reference}"}}]}}',
    )

    assert CHECK_FIXTURES(tmp_path) == [f"sample: missing referenced fixture {reference}"]


def test_expected_json_fixture_reference_counts_as_used(tmp_path: Path) -> None:
    _write_fixture(
        tmp_path,
        expected=('{"cases": [{"input_file": "input.csv", "extra_file": "data.json"}]}'),
    )
    (tmp_path / "sample" / "data.json").write_text("{}", encoding="utf-8")

    assert CHECK_FIXTURES(tmp_path) == []


def test_invalid_expected_json_fails(tmp_path: Path) -> None:
    _write_fixture(tmp_path, expected="{")

    assert CHECK_FIXTURES(tmp_path) == [
        "sample: invalid JSON expected.json: "
        "line 1, column 2: Expecting property name enclosed in double quotes"
    ]


@pytest.mark.parametrize(
    ("expected", "message"),
    [
        (
            "[]",
            "sample/expected.json: JSON root must be an object, got list",
        ),
        ('{"cases": {}}', "sample: expected.json cases must be a list"),
        ('{"cases": []}', "sample: expected.json has no cases"),
        ('{"cases": [1]}', "sample: expected.json case 1 must be an object"),
        (
            '{"cases": [{"name": 1}]}',
            "sample: expected.json case 1 name must be a string",
        ),
        (
            '{"cases": [{"name": "a"}, {"name": "a"}]}',
            "sample: duplicate case name 'a' in expected.json",
        ),
    ],
)
def test_invalid_expected_json_shape_fails(tmp_path: Path, expected: str, message: str) -> None:
    _write_fixture(tmp_path, expected=expected)

    assert CHECK_FIXTURES(tmp_path) == [message]


def test_invalid_named_json_fixture_fails(tmp_path: Path) -> None:
    _write_fixture(tmp_path)
    (tmp_path / "sample" / "parallel_normals.json").write_text("[]", encoding="utf-8")
    _write_test_file(tmp_path, 'load_json(GOLDEN_DIR, "parallel_normals.json")')

    assert CHECK_FIXTURES(tmp_path) == [
        "sample/parallel_normals.json: JSON root must be an object, got list"
    ]


def test_helper_fixture_reference_counts_as_used(tmp_path: Path) -> None:
    _write_fixture(tmp_path)
    (tmp_path / "sample" / "extra.csv").write_text("X\n1\n", encoding="utf-8")
    _write_generator(tmp_path, "input.csv", "extra.csv")
    (tmp_path / "helpers.py").write_text(
        "from tests.golden.golden_checks import load_table\n\n"
        'EXTRA_FILE = "extra.csv"\n\n'
        "def load_extra(directory):\n"
        "    return load_table(directory, EXTRA_FILE)\n",
        encoding="utf-8",
    )

    assert CHECK_FIXTURES(tmp_path) == []


@pytest.mark.parametrize(
    "assignment",
    ['EXTRA_FILE = "missing.csv"', 'EXTRA_FILE: str = "missing.csv"'],
)
def test_missing_constant_fixture_fails(tmp_path: Path, assignment: str) -> None:
    _write_fixture(tmp_path)
    (tmp_path / "test_sample_golden.py").write_text(
        "from pathlib import Path\n\n"
        'GOLDEN_DIR = Path(__file__).parent / "sample"\n'
        f"{assignment}\n\n"
        "def test_sample() -> None:\n"
        "    load_table(GOLDEN_DIR, EXTRA_FILE)\n",
        encoding="utf-8",
    )

    assert CHECK_FIXTURES(tmp_path) == [
        "test_sample_golden.py: missing fixture missing.csv in sample/"
    ]


def test_test_file_without_loader_call_fails(tmp_path: Path) -> None:
    _write_fixture(tmp_path)
    (tmp_path / "test_sample_golden.py").write_text(
        'from pathlib import Path\n\nGOLDEN_DIR = Path(__file__).parent / "sample"\n',
        encoding="utf-8",
    )

    assert CHECK_FIXTURES(tmp_path) == ["test_sample_golden.py: missing shared loader call"]


def test_load_expected_counts_as_shared_loader(tmp_path: Path) -> None:
    _write_fixture(tmp_path)
    _write_test_file(tmp_path, "load_expected(GOLDEN_DIR)")

    assert CHECK_FIXTURES(tmp_path) == []


def test_fixture_name_in_test_message_is_ignored(tmp_path: Path) -> None:
    _write_fixture(tmp_path)
    _write_test_file(
        tmp_path,
        'load_table(GOLDEN_DIR)\nprint("missing.csv", "missing.json")',
    )

    assert CHECK_FIXTURES(tmp_path) == []


def test_path_join_fixture_name_counts_as_used(tmp_path: Path) -> None:
    _write_fixture(tmp_path)
    (tmp_path / "sample" / "extra.csv").write_text("X\n1\n", encoding="utf-8")
    _write_generator(tmp_path, "input.csv", "extra.csv")
    _write_test_file(tmp_path, 'load_table(GOLDEN_DIR)\npath = GOLDEN_DIR / "extra.csv"')

    assert CHECK_FIXTURES(tmp_path) == []


def test_non_fixture_path_join_is_ignored(tmp_path: Path) -> None:
    _write_fixture(tmp_path)
    _write_test_file(
        tmp_path,
        'load_table(GOLDEN_DIR)\npath = Path(tmp_path) / "output.csv"',
    )

    assert CHECK_FIXTURES(tmp_path) == []


def test_missing_path_join_fixture_fails(tmp_path: Path) -> None:
    _write_fixture(tmp_path)
    _write_test_file(tmp_path, 'load_table(GOLDEN_DIR)\npath = GOLDEN_DIR / "missing.csv"')

    assert CHECK_FIXTURES(tmp_path) == [
        "test_sample_golden.py: missing fixture missing.csv in sample/"
    ]


def test_uneven_csv_row_fails(tmp_path: Path) -> None:
    _write_fixture(tmp_path)
    (tmp_path / "sample" / "input.csv").write_text("X,Y\n1\n", encoding="utf-8")

    assert CHECK_FIXTURES(tmp_path) == [
        "sample/input.csv: row 2 has the wrong number of columns: 1 instead of 2"
    ]


def test_empty_csv_fails(tmp_path: Path) -> None:
    _write_fixture(tmp_path)
    (tmp_path / "sample" / "input.csv").write_text("", encoding="utf-8")

    assert CHECK_FIXTURES(tmp_path) == ["sample/input.csv: CSV file is empty"]


@pytest.mark.parametrize(
    ("file_name", "content"),
    [
        ("extra.csv", "X\n1\n"),
        ("extra.json", "{}"),
    ],
)
def test_unused_fixture_file_fails(tmp_path: Path, file_name: str, content: str) -> None:
    _write_fixture(tmp_path)
    (tmp_path / "sample" / file_name).write_text(content, encoding="utf-8")
    if file_name.endswith(".csv"):
        _write_generator(tmp_path, "input.csv", file_name)

    assert CHECK_FIXTURES(tmp_path) == [f"sample: unused fixture file {file_name}"]


def test_unused_fixture_directory_fails(tmp_path: Path) -> None:
    _write_fixture(tmp_path)
    (tmp_path / "test_sample_golden.py").unlink()
    _write_fixture(tmp_path, fixture_name="other", test_name="test_other_golden.py")

    assert CHECK_FIXTURES(tmp_path) == ["sample: unused fixture directory"]


@pytest.mark.parametrize(
    ("loader", "fixture_name"),
    [
        ("load_table", "named_missing.csv"),
        ("load_json", "parallel_normals.json"),
    ],
)
def test_missing_test_named_fixture_fails(tmp_path: Path, loader: str, fixture_name: str) -> None:
    _write_fixture(tmp_path)
    _write_test_file(tmp_path, f'{loader}(GOLDEN_DIR, "{fixture_name}")')

    assert CHECK_FIXTURES(tmp_path) == [
        f"test_sample_golden.py: missing fixture {fixture_name} in sample/"
    ]


def test_missing_fixture_directory_fails(tmp_path: Path) -> None:
    (tmp_path / "test_sample_golden.py").write_text(
        'from pathlib import Path\n\nGOLDEN_DIR = Path(__file__).parent / "missing"\n',
        encoding="utf-8",
    )

    assert CHECK_FIXTURES(tmp_path) == ["test_sample_golden.py: missing fixture directory missing/"]
