#!/usr/bin/env python3
"""Fail when golden tests bypass the shared loaders."""

from pathlib import Path
import re


def check_golden_shared_loaders(golden_dir: Path) -> list[str]:
    violations: list[str] = []

    for path in sorted(golden_dir.glob("*.py")):
        if path.name == "golden_checks.py":
            continue
        text = path.read_text(encoding="utf-8")
        relative = path.relative_to(golden_dir)

        for line_number, line in enumerate(text.splitlines(), 1):
            stripped = line.strip()
            if stripped.startswith("import csv") or stripped.startswith("from csv"):
                violations.append(f"{relative}:{line_number}: {line}")

        if re.search(
            r"expected\.json[\s\S]{0,120}(?:read_text|\.open\(|json\.load)"
            r"|(?:read_text|\.open\(|json\.load)[\s\S]{0,120}expected\.json",
            text,
        ):
            violations.append(f"{relative}: direct read of expected.json")

        if re.search(
            r"\.csv[\s\S]{0,120}(?:read_text|\.open\(|read_csv|read_table)"
            r"|(?:read_text|\.open\(|read_csv|read_table)[\s\S]{0,120}\.csv",
            text,
        ):
            violations.append(f"{relative}: direct read of a CSV file")

        if "csv.reader" in text or "csv.DictReader" in text:
            violations.append(f"{relative}: direct use of the csv module")

    return violations


def main() -> int:
    golden_dir = Path(__file__).resolve().parents[1] / "backend" / "tests" / "golden"
    violations = check_golden_shared_loaders(golden_dir)

    if violations:
        print(
            "Golden tests must use tests.golden.golden_checks for CSV and "
            "expected JSON loading."
        )
        print("\n".join(violations))
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
