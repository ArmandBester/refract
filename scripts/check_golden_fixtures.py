#!/usr/bin/env python3
"""Fail when a golden fixture directory is missing required files."""

import ast
import json
from pathlib import Path


def _last_string(node: ast.AST) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
        right = _last_string(node.right)
        if right is not None:
            return right
        return _last_string(node.left)
    return None


def _fixture_dir_name(tree: ast.Module) -> str | None:
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "GOLDEN_DIR"
            for target in node.targets
        ):
            return _last_string(node.value)
    return None


def _csv_names(tree: ast.Module) -> list[str]:
    names = {
        node.value
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and node.value.lower().endswith(".csv")
    }
    return sorted(names)


def referenced_csvs(value: object) -> list[str]:
    if isinstance(value, str):
        return [value] if value.lower().endswith(".csv") else []
    if isinstance(value, list):
        refs: list[str] = []
        for item in value:
            refs.extend(referenced_csvs(item))
        return refs
    if isinstance(value, dict):
        refs = []
        for item in value.values():
            refs.extend(referenced_csvs(item))
        return refs
    return []


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    golden_dir = root / "backend" / "tests" / "golden"
    violations: list[str] = []

    for directory in sorted(path for path in golden_dir.iterdir() if path.is_dir()):
        if directory.name == "__pycache__":
            continue
        relative = directory.relative_to(root)
        expected_path = directory / "expected.json"
        if not expected_path.is_file():
            violations.append(f"{relative}: missing expected.json")
        else:
            expected = json.loads(expected_path.read_text(encoding="utf-8"))
            for csv_name in sorted(set(referenced_csvs(expected))):
                if not (directory / csv_name).is_file():
                    violations.append(f"{relative}: missing referenced CSV {csv_name}")
        if not any(directory.glob("*.csv")):
            violations.append(f"{relative}: missing input CSV")

    for test_path in sorted(golden_dir.glob("test_*.py")):
        tree = ast.parse(test_path.read_text(encoding="utf-8"))
        fixture_name = _fixture_dir_name(tree)
        if fixture_name is None:
            violations.append(f"{test_path.relative_to(root)}: missing GOLDEN_DIR")
            continue
        fixture_dir = golden_dir / fixture_name
        for csv_name in _csv_names(tree):
            if not (fixture_dir / csv_name).is_file():
                violations.append(
                    f"{test_path.relative_to(root)}: missing CSV {csv_name} "
                    f"in {fixture_name}/"
                )

    if violations:
        print(
            "Golden fixture directories must contain expected.json and all "
            "referenced CSV inputs."
        )
        print("\n".join(violations))
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
