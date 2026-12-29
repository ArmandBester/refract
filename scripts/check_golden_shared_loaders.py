#!/usr/bin/env python3
"""Fail when golden tests bypass the shared loaders."""

import ast
from pathlib import Path

DIRECT_READ_CALLS = {
    "open",
    "load",
    "loadtxt",
    "genfromtxt",
    "fromfile",
    "fromregex",
    "memmap",
    "loadmat",
    "load_npz",
    "recfromcsv",
    "recfromtxt",
}

# Rare valid direct reads: key is (<path relative to golden dir>, <read name>).
# Entries must match a detected read; stale entries fail the guard.
EXEMPTIONS: dict[tuple[str, str], str] = {}


def _is_direct_read(name: str) -> bool:
    return name.startswith("read_") or name in DIRECT_READ_CALLS


def _reference_name(node: ast.AST) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return None


def _getattr_read_name(node: ast.AST) -> str | None:
    if not isinstance(node, ast.Call) or _reference_name(node.func) != "getattr":
        return None
    if len(node.args) < 2:
        return None
    argument = node.args[1]
    if (
        isinstance(argument, ast.Constant)
        and isinstance(argument.value, str)
        and _is_direct_read(argument.value)
    ):
        return argument.value
    return None


def check_golden_shared_loaders(
    golden_dir: Path,
    exemptions: dict[tuple[str, str], str] | None = None,
) -> list[str]:
    if not golden_dir.is_dir():
        return [f"golden directory not found: {golden_dir}"]
    nested = sorted(
        path.relative_to(golden_dir)
        for path in golden_dir.rglob("*.py")
        if path.parent != golden_dir
    )
    if nested:
        return [f"{relative}: nested Python file not allowed" for relative in nested]
    if not any(path.is_file() for path in golden_dir.glob("test_*.py")):
        return [f"golden test set is empty: {golden_dir}"]

    allowed = EXEMPTIONS if exemptions is None else exemptions
    violations: list[str] = []
    used_exemptions: set[tuple[str, str]] = set()

    for path in sorted(golden_dir.glob("*.py")):
        if path.name == "golden_checks.py":
            continue
        relative = path.relative_to(golden_dir)
        tree = ast.parse(path.read_text(encoding="utf-8"))
        read_hits: set[tuple[int, str]] = set()

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                if any(alias.name == "csv" for alias in node.names):
                    violations.append(f"{relative}:{node.lineno}: import csv")
            elif isinstance(node, ast.ImportFrom):
                if node.module == "csv":
                    violations.append(f"{relative}:{node.lineno}: from csv import")
                else:
                    for alias in node.names:
                        if _is_direct_read(alias.name):
                            read_hits.add((node.lineno, alias.name))
            else:
                reference = _reference_name(node)
                if reference is not None and _is_direct_read(reference):
                    read_hits.add((node.lineno, reference))
                getattr_read = _getattr_read_name(node)
                if getattr_read is not None:
                    read_hits.add((node.lineno, getattr_read))

        for line_number, name in sorted(read_hits):
            key = (relative.as_posix(), name)
            if key in allowed:
                used_exemptions.add(key)
                continue
            violations.append(f"{relative}:{line_number}: direct fixture read {name}")

    for relative_path, name in sorted(set(allowed) - used_exemptions):
        violations.append(
            f"{relative_path}: stale exemption for direct read {name}"
        )
    return violations


def main() -> int:
    golden_dir = Path(__file__).resolve().parents[1] / "backend" / "tests" / "golden"
    violations = check_golden_shared_loaders(golden_dir)

    if violations:
        print("Golden tests must use tests.golden.golden_checks for fixture loading.")
        print("\n".join(violations))
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
