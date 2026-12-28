#!/usr/bin/env python3
"""Fail when golden tests bypass the shared loaders."""

import ast
from pathlib import Path

DIRECT_READ_CALLS = {
    "open",
    "read_text",
    "read_bytes",
    "read_csv",
    "read_table",
    "read_json",
    "read_excel",
    "load",
    "loadtxt",
    "genfromtxt",
}


def _call_name(node: ast.Call) -> str | None:
    if isinstance(node.func, ast.Name):
        return node.func.id
    if isinstance(node.func, ast.Attribute):
        return node.func.attr
    return None


def check_golden_shared_loaders(golden_dir: Path) -> list[str]:
    violations: list[str] = []

    for path in sorted(golden_dir.glob("*.py")):
        if path.name == "golden_checks.py":
            continue
        relative = path.relative_to(golden_dir)
        tree = ast.parse(path.read_text(encoding="utf-8"))

        for node in ast.walk(tree):
            if isinstance(node, ast.Import) and any(
                alias.name == "csv" for alias in node.names
            ):
                violations.append(f"{relative}:{node.lineno}: import csv")
            elif isinstance(node, ast.ImportFrom) and node.module == "csv":
                violations.append(f"{relative}:{node.lineno}: from csv import")

        read_lines = sorted(
            {
                node.lineno
                for node in ast.walk(tree)
                if isinstance(node, ast.Call)
                and _call_name(node) in DIRECT_READ_CALLS
            }
        )
        for line_number in read_lines:
            violations.append(f"{relative}:{line_number}: direct fixture read")

    return violations


def main() -> int:
    golden_dir = Path(__file__).resolve().parents[1] / "backend" / "tests" / "golden"
    violations = check_golden_shared_loaders(golden_dir)

    if violations:
        print(
            "Golden tests must use tests.golden.golden_checks for fixture "
            "loading."
        )
        print("\n".join(violations))
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
