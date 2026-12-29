#!/usr/bin/env python3
"""Fail when golden fixture data is missing, incomplete, or malformed."""

import ast
import csv
import json
import re
import sys
from pathlib import Path

_BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from tests.golden.golden_shapes import csv_shape_error, json_shape_error  # noqa: E402

FIXTURE_SUFFIXES = (".csv", ".json")
INPUT_SUFFIXES = (".csv", ".json", ".tsv", ".txt")
LOADER_CALLS = {"load_table", "load_rows", "load_json", "load_expected"}
_R_STRING_LITERAL = re.compile(
    r"""#.*|"((?:\\.|[^"\\])*)"|'((?:\\.|[^'\\])*)'"""
)


def _load_python_tree(
    path: Path, relative: Path
) -> tuple[ast.Module | None, list[str]]:
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        return None, [f"{relative}: cannot read Python file: {error}"]
    try:
        return ast.parse(text, filename=str(relative)), []
    except SyntaxError as error:
        location = f"line {error.lineno}"
        if error.offset is not None:
            location += f", column {error.offset}"
        return None, [
            f"{relative}: invalid Python: {location}: {error.msg}"
        ]


def _last_string(node: ast.AST) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
        right = _last_string(node.right)
        return right if right is not None else _last_string(node.left)
    return None


def _fixture_dir_name(tree: ast.Module) -> str | None:
    for node in tree.body:
        if (
            isinstance(node, ast.Assign)
            and isinstance(node.targets[0], ast.Name)
            and node.targets[0].id == "GOLDEN_DIR"
        ):
            return _last_string(node.value)
    return None


def _call_name(node: ast.Call) -> str | None:
    if isinstance(node.func, ast.Name):
        return node.func.id
    if isinstance(node.func, ast.Attribute):
        return node.func.attr
    return None


def _module_constants(tree: ast.Module) -> dict[str, str]:
    constants: dict[str, str] = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
            value = node.value
        elif isinstance(node, ast.AnnAssign):
            target = node.target
            value = node.value
        else:
            continue
        if (
            isinstance(target, ast.Name)
            and isinstance(value, ast.Constant)
            and isinstance(value.value, str)
        ):
            constants[target.id] = value.value
    return constants


def _fixture_strings(node: ast.AST, constants: dict[str, str]) -> set[str]:
    names: set[str] = set()
    for child in ast.walk(node):
        value: object = None
        if isinstance(child, ast.Constant):
            value = child.value
        elif isinstance(child, ast.Name):
            value = constants.get(child.id)
        if isinstance(value, str):
            names.add(value)
    return {name for name in names if name.lower().endswith(FIXTURE_SUFFIXES)}


def _contains_golden_dir(node: ast.AST) -> bool:
    return any(
        isinstance(child, ast.Name) and child.id == "GOLDEN_DIR"
        for child in ast.walk(node)
    )


def _fixture_names(tree: ast.Module, constants: dict[str, str]) -> list[str]:
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and _call_name(node) in LOADER_CALLS:
            for argument in [
                *node.args,
                *(keyword.value for keyword in node.keywords),
            ]:
                names.update(_fixture_strings(argument, constants))
        elif (
            isinstance(node, ast.BinOp)
            and isinstance(node.op, ast.Div)
            and _contains_golden_dir(node.left)
        ):
            names.update(_fixture_strings(node.right, constants))
    return sorted(names)


def _uses_shared_loader(tree: ast.Module) -> bool:
    return any(
        isinstance(node, ast.Call) and _call_name(node) in LOADER_CALLS
        for node in ast.walk(tree)
    )


def _uses_default_input(tree: ast.Module) -> bool:
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        if len(node.args) > 1 or any(
            keyword.arg == "name" for keyword in node.keywords
        ):
            continue
        if _call_name(node) in {"load_table", "load_rows"}:
            return True
    return False


def _fixture_refs(value: object) -> set[str]:
    if isinstance(value, str):
        return {value} if value.lower().endswith(FIXTURE_SUFFIXES) else set()
    if isinstance(value, dict):
        value = list(value.values())
    if isinstance(value, list):
        return {ref for item in value for ref in _fixture_refs(item)}
    return set()


def _load_json_object(
    path: Path, relative: Path
) -> tuple[dict[str, object] | None, list[str]]:
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        return None, [f"{relative}: cannot read JSON {path.name}: {error}"]
    try:
        data = json.loads(text)
    except json.JSONDecodeError as error:
        return None, [
            (
                f"{relative}: invalid JSON {path.name}: "
                f"line {error.lineno}, column {error.colno}: {error.msg}"
            )
        ]
    error = json_shape_error(data, f"{relative}/{path.name}")
    if error is not None:
        return None, [error]
    assert isinstance(data, dict)
    return data, []


def _expected_shape_violations(
    relative: Path, expected: dict[str, object]
) -> list[str]:
    if "cases" not in expected:
        return []
    cases = expected["cases"]
    if not isinstance(cases, list):
        return [f"{relative}: expected.json cases must be a list"]
    if not cases:
        return [f"{relative}: expected.json has no cases"]

    violations: list[str] = []
    names: set[str] = set()
    for index, case in enumerate(cases, start=1):
        if not isinstance(case, dict):
            violations.append(
                f"{relative}: expected.json case {index} must be an object"
            )
            continue
        if "name" not in case:
            continue
        name = case["name"]
        if not isinstance(name, str):
            violations.append(
                f"{relative}: expected.json case {index} name must be a string"
            )
        elif name in names:
            violations.append(
                f"{relative}: duplicate case name {name!r} in expected.json"
            )
        else:
            names.add(name)
    return violations


def _csv_violations(path: Path, relative: Path) -> list[str]:
    try:
        with path.open(newline="", encoding="utf-8") as handle:
            rows = list(csv.reader(handle))
    except (OSError, UnicodeDecodeError, csv.Error) as error:
        return [f"{relative}: cannot read CSV {path.name}: {error}"]
    error = csv_shape_error(rows, f"{relative}/{path.name}")
    return [error] if error is not None else []


def _r_string_literals(text: str) -> list[str]:
    literals: list[str] = []
    for match in _R_STRING_LITERAL.finditer(text):
        double, single = match.group(1, 2)
        if double is not None:
            literals.append(double)
        elif single is not None:
            literals.append(single)
    return literals


def _generator_input_violations(
    directory: Path, relative: Path, text: str
) -> list[str]:
    violations: list[str] = []
    input_names: set[str] = set()
    for literal in sorted(set(_r_string_literals(text))):
        normalized = literal.replace("\\", "/")
        if not normalized.lower().endswith(INPUT_SUFFIXES):
            continue
        parts = normalized.split("/")
        name = parts[-1]
        if len(parts) > 1 and parts[-2] != relative.as_posix():
            violations.append(
                f"{relative}: generate.R reads input outside fixture directory: {literal}"
            )
            continue
        input_names.add(name)
        if not (directory / name).is_file():
            violations.append(f"{relative}: generate.R reads missing input {name}")
    for csv_path in sorted(directory.glob("*.csv")):
        if csv_path.name not in input_names:
            violations.append(
                f"{relative}: CSV {csv_path.name} is not read by generate.R"
            )
    return violations


def check_golden_fixtures(golden_dir: Path) -> list[str]:
    if not golden_dir.is_dir():
        return [f"golden directory not found: {golden_dir}"]
    if not any(path.is_file() for path in golden_dir.glob("test_*.py")):
        return [f"golden test set is empty: {golden_dir}"]

    violations: list[str] = []
    fixture_usage: dict[str, set[str]] = {}
    helper_fixture_names: set[str] = set()

    for python_path in sorted(golden_dir.glob("*.py")):
        relative = python_path.relative_to(golden_dir)
        tree, python_violations = _load_python_tree(python_path, relative)
        if tree is None:
            violations.extend(python_violations)
            continue
        constants = _module_constants(tree)
        fixture_dir_name = _fixture_dir_name(tree)
        named_fixtures = _fixture_names(tree, constants)
        if fixture_dir_name is None:
            if relative.name.startswith("test_"):
                violations.append(f"{relative}: missing GOLDEN_DIR")
            else:
                helper_fixture_names.update(named_fixtures)
            continue
        fixture_dir = golden_dir / fixture_dir_name
        if not fixture_dir.is_dir():
            violations.append(
                f"{relative}: missing fixture directory {fixture_dir_name}/"
            )
            continue
        if not _uses_shared_loader(tree):
            violations.append(f"{relative}: missing shared loader call")
        used_names = fixture_usage.setdefault(fixture_dir_name, set())
        used_names.update(named_fixtures)
        if _uses_default_input(tree):
            used_names.add("input.csv")
        for fixture_file in named_fixtures:
            if not (fixture_dir / fixture_file).is_file():
                violations.append(
                    f"{relative}: missing fixture {fixture_file} in {fixture_dir_name}/"
                )

    for directory in sorted(path for path in golden_dir.iterdir() if path.is_dir()):
        if directory.name == "__pycache__":
            continue
        relative = directory.relative_to(golden_dir)
        generator_path = directory / "generate.R"
        if not generator_path.is_file():
            violations.append(f"{relative}: missing generate.R")
        else:
            generator_text = generator_path.read_text(encoding="utf-8")
            if not generator_text.strip():
                violations.append(f"{relative}/generate.R: file is empty")
            else:
                violations.extend(
                    _generator_input_violations(directory, relative, generator_text)
                )
        expected_path = directory / "expected.json"
        referenced_names: set[str] = set()
        if not expected_path.is_file():
            violations.append(f"{relative}: missing expected.json")
        else:
            expected, json_violations = _load_json_object(expected_path, relative)
            violations.extend(json_violations)
            if expected is not None:
                violations.extend(_expected_shape_violations(relative, expected))
                referenced_names = _fixture_refs(expected)
                for fixture_name in sorted(referenced_names):
                    if not (directory / fixture_name).is_file():
                        violations.append(
                            f"{relative}: missing referenced fixture {fixture_name}"
                        )

        for json_path in sorted(directory.glob("*.json")):
            if json_path == expected_path:
                continue
            _, json_violations = _load_json_object(json_path, relative)
            violations.extend(json_violations)

        csv_paths = sorted(directory.glob("*.csv"))
        for csv_path in csv_paths:
            violations.extend(_csv_violations(csv_path, relative))
        if not csv_paths:
            violations.append(f"{relative}: missing input CSV")

        used_names = fixture_usage.get(directory.name)
        if used_names is None:
            violations.append(f"{relative}: unused fixture directory")
            continue
        used_names = used_names | helper_fixture_names | referenced_names | {"expected.json"}
        for fixture_path in sorted(
            [*directory.glob("*.csv"), *directory.glob("*.json")]
        ):
            if fixture_path.name not in used_names:
                violations.append(
                    f"{relative}: unused fixture file {fixture_path.name}"
                )

    return violations


def main() -> int:
    golden_dir = Path(__file__).resolve().parents[1] / "backend" / "tests" / "golden"
    violations = check_golden_fixtures(golden_dir)

    if violations:
        print("Golden fixture data is missing, incomplete, or malformed.")
        print("\n".join(violations))
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
