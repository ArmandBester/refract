#!/usr/bin/env python3
"""Fail when a golden fixture directory is missing required files."""

from pathlib import Path


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    golden_dir = root / "backend" / "tests" / "golden"
    violations: list[str] = []

    for directory in sorted(path for path in golden_dir.iterdir() if path.is_dir()):
        if directory.name == "__pycache__":
            continue
        relative = directory.relative_to(root)
        if not (directory / "expected.json").is_file():
            violations.append(f"{relative}: missing expected.json")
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
