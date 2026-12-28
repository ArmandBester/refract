#!/usr/bin/env python3
"""Fail when golden tests import csv directly."""

from pathlib import Path
import sys


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    golden_dir = root / "backend" / "tests" / "golden"
    violations: list[str] = []

    for path in sorted(golden_dir.glob("*.py")):
        if path.name == "golden_checks.py":
            continue
        for line_number, line in enumerate(
            path.read_text(encoding="utf-8").splitlines(), 1
        ):
            stripped = line.strip()
            if stripped.startswith("import csv") or stripped.startswith("from csv"):
                violations.append(
                    f"{path.relative_to(root)}:{line_number}: {line}"
                )

    if violations:
        print(
            "Direct csv imports are not allowed in golden tests; "
            "use tests.golden.golden_checks instead."
        )
        print("\n".join(violations))
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
