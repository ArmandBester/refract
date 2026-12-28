#!/usr/bin/env python3
"""Fail when a golden fixture directory is missing required files."""

import json
from pathlib import Path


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

    if violations:
        print(
            "Golden fixture directories must contain expected.json and at least "
            "one CSV input."
        )
        print("\n".join(violations))
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
