#!/usr/bin/env python3
"""Fail when golden tests bypass shared loaders or call R or subprocesses."""

import ast
from pathlib import Path

PROCESS_CALLS = {
    "create_subprocess_exec",
    "create_subprocess_shell",
    "execl",
    "execle",
    "execlp",
    "execlpe",
    "execv",
    "execve",
    "execvp",
    "execvpe",
    "fork",
    "forkpty",
    "popen",
    "posix_spawn",
    "posix_spawnp",
    "spawnl",
    "spawnle",
    "spawnlp",
    "spawnlpe",
    "spawnv",
    "spawnve",
    "spawnvp",
    "spawnvpe",
    "startfile",
    "system",
}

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


def _is_blocked_module(name: str) -> bool:
    return name == "subprocess" or name == "rpy2" or name.startswith("rpy2.")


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


def _getattr_name(node: ast.AST) -> str | None:
    if not isinstance(node, ast.Call) or _reference_name(node.func) != "getattr":
        return None
    if len(node.args) < 2:
        return None
    argument = node.args[1]
    if isinstance(argument, ast.Constant) and isinstance(argument.value, str):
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
        tree, python_violations = _load_python_tree(path, relative)
        if tree is None:
            violations.extend(python_violations)
            continue
        read_hits: set[tuple[int, str]] = set()
        process_hits: set[tuple[int, str]] = set()

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name == "csv":
                        violations.append(f"{relative}:{node.lineno}: import csv")
                    elif _is_blocked_module(alias.name):
                        violations.append(
                            f"{relative}:{node.lineno}: blocked import {alias.name}"
                        )
            elif isinstance(node, ast.ImportFrom):
                module = node.module or ""
                if module == "csv":
                    violations.append(f"{relative}:{node.lineno}: from csv import")
                elif _is_blocked_module(module):
                    violations.append(
                        f"{relative}:{node.lineno}: blocked import {module}"
                    )
                else:
                    for alias in node.names:
                        if alias.name in PROCESS_CALLS:
                            violations.append(
                                f"{relative}:{node.lineno}: blocked process import {alias.name}"
                            )
                        elif _is_direct_read(alias.name):
                            read_hits.add((node.lineno, alias.name))
            else:
                reference = _reference_name(node)
                if reference is not None and _is_direct_read(reference):
                    read_hits.add((node.lineno, reference))
                if isinstance(node, ast.Call):
                    call_name = _reference_name(node.func)
                    if call_name in PROCESS_CALLS:
                        process_hits.add((node.lineno, call_name))
                getattr_name = _getattr_name(node)
                if getattr_name is not None:
                    if _is_direct_read(getattr_name):
                        read_hits.add((node.lineno, getattr_name))
                    if getattr_name in PROCESS_CALLS:
                        process_hits.add((node.lineno, getattr_name))

        for line_number, name in sorted(process_hits):
            violations.append(f"{relative}:{line_number}: blocked subprocess call {name}")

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
        print("Golden tests must use shared loaders and must not call R or subprocesses.")
        print("\n".join(violations))
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
