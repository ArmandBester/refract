"""Assumption checklist for the ROUT outlier analysis."""

from __future__ import annotations

from app.stats.common import AssumptionCheck
from app.stats.rout_models import RoutColumnResult, RoutParams


def _titles(columns: list[RoutColumnResult], *, with_n: bool = False) -> str:
    if with_n:
        return ", ".join(f'"{column.title}" (n={column.n})' for column in columns)
    return ", ".join(f'"{column.title}"' for column in columns)


def build_checks(params: RoutParams, columns: list[RoutColumnResult]) -> list[AssumptionCheck]:
    checks: list[AssumptionCheck] = []

    non_numeric = [column for column in columns if column.non_numeric > 0]
    checks.append(
        AssumptionCheck(
            name="Numeric data",
            status="warning" if non_numeric else "passed",
            detail=(
                "Non-numeric or non-finite cells were ignored in: "
                + ", ".join(f'"{c.title}" ({c.non_numeric})' for c in non_numeric)
                if non_numeric
                else "All non-empty cells were numeric and finite."
            ),
        )
    )

    empty = [column for column in columns if column.n == 0]
    small = [column for column in columns if 0 < column.n < 3]
    checks.append(
        AssumptionCheck(
            name="At least 3 numeric values",
            status="failed" if empty else ("warning" if small else "passed"),
            detail=(
                "Columns without enough numeric values: "
                + _titles([column for column in columns if column.n < 3], with_n=True)
                if (empty or small)
                else "Every column has at least 3 numeric values."
            ),
        )
    )

    eligible = [column for column in columns if column.n >= 3]
    unusable = [column for column in eligible if not column.available]
    checks.append(
        AssumptionCheck(
            name="Variable data",
            status=("not_applicable" if not eligible else ("warning" if unusable else "passed")),
            detail=(
                "ROUT is undefined for: " + _titles(unusable)
                if unusable
                else (
                    "No column has at least 3 numeric values."
                    if not eligible
                    else "Every column with at least 3 values is variable."
                )
            ),
        )
    )

    low_df = [column for column in eligible if column.n < 4]
    checks.append(
        AssumptionCheck(
            name="At least 4 numeric values (3 degrees of freedom)",
            status=("not_applicable" if not eligible else ("warning" if low_df else "passed")),
            detail=(
                "Low power to detect outliers in: " + _titles(low_df, with_n=True)
                if low_df
                else (
                    "No column has at least 3 numeric values."
                    if not eligible
                    else "Every eligible column has at least 4 numeric values."
                )
            ),
        )
    )

    checks.append(
        AssumptionCheck(
            name="Gaussian scatter apart from outliers",
            status="not_applicable",
            detail=(
                "ROUT assumes the bulk of the residuals follows a Gaussian distribution; "
                "this cannot be tested automatically. Outliers are flagged at "
                f"Q = {params.q} and should be inspected, not removed mechanically."
            ),
        )
    )
    return checks
