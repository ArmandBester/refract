#!/usr/bin/env python3
"""Fail when golden fixture data is missing or incomplete."""

import ast
import json
from pathlib import Path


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


def _test_fixture_names(tree: ast.Module) -> list[str]:
    return sorted(
        {
            node.value
            for node in ast.walk(tree)
            if isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and node.value.lower().endswith((".csv", ".json"))
        }
    )


def _csv_refs(value: object) -> set[str]:
    if isinstance(value, str):
        return {value} if value.lower().endswith(".csv") else set()
    if isinstance(value, dict):
        value = list(value.values())
    if isinstance(value, list):
        refs: set[str] = set()
        for item in value:
            refs.update(_csv_refs(item))
        return refs
    return set()


def check_golden_fixtures(golden_dir: Path) -> list[str]:
    violations: list[str] = []

    for directory in sorted(path for path in golden_dir.iterdir() if path.is_dir()):
        if directory.name == "__pycache__":
            continue
        relative = directory.relative_to(golden_dir)
        expected_path = directory / "expected.json"
        if not expected_path.is_file():
            violations.append(f"{relative}: missing expected.json")
        else:
            expected = json.loads(expected_path.read_text(encoding="utf-8"))
            for csv_name in sorted(_csv_refs(expected)):
                if not (directory / csv_name).is_file():
                    violations.append(f"{relative}: missing referenced CSV {csv_name}")
        if not any(directory.glob("*.csv")):
            violations.append(f"{relative}: missing input CSV")

    for test_path in sorted(golden_dir.glob("test_*.py")):
        relative = test_path.relative_to(golden_dir)
        tree = ast.parse(test_path.read_text(encoding="utf-8"))
        fixture_dir_name = _fixture_dir_name(tree)
        if fixture_dir_name is None:
            violations.append(f"{relative}: missing GOLDEN_DIR")
            continue
        fixture_dir = golden_dir / fixture_dir_name
        if not fixture_dir.is_dir():
            violations.append(f"{relative}: missing fixture directory {fixture_dir_name}/")
            continue
        for fixture_file in _test_fixture_names(tree):
            if not (fixture_dir / fixture_file).is_file():
                violations.append(
                    f"{relative}: missing fixture {fixture_file} in {fixture_dir_name}/"
                )

    return violations


def main() -> int:
    golden_dir = Path(__file__).resolve().parents[1] / "backend" / "tests" / "golden"
    violations = check_golden_fixtures(golden_dir)

    if violations:
        print("Golden fixture data is missing or incomplete.")
        print("\n".join(violations))
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
