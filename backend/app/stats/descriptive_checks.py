from __future__ import annotations

from app.stats.descriptive_models import AssumptionCheck, ColumnStats, DescriptiveParams


def _titles(columns: list[ColumnStats], *, with_n: bool = False) -> str:
    if with_n:
        return ", ".join(f'"{column.title}" (n={column.n})' for column in columns)
    return ", ".join(f'"{column.title}"' for column in columns)


def build_checks(params: DescriptiveParams, columns: list[ColumnStats]) -> list[AssumptionCheck]:
    """Build the table-level assumptions checklist for descriptive statistics."""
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
    small3 = [column for column in columns if 0 < column.n < 3]
    checks.append(
        AssumptionCheck(
            name="At least 3 numeric values per column",
            status="failed" if empty else ("warning" if small3 else "passed"),
            detail=(
                "Columns without enough numeric values: "
                + _titles([column for column in columns if column.n < 3], with_n=True)
                if (empty or small3)
                else "Every column has at least 3 numeric values."
            ),
        )
    )

    eligible = [column for column in columns if column.n > 0]
    small4 = [column for column in columns if 0 < column.n < 4]
    checks.append(
        AssumptionCheck(
            name="At least 4 numeric values for kurtosis",
            status=("not_applicable" if not eligible else ("warning" if small4 else "passed")),
            detail=(
                "Kurtosis unavailable for: " + _titles(small4, with_n=True)
                if small4
                else (
                    "No numeric values are present."
                    if not eligible
                    else "Every non-empty column has at least 4 numeric values."
                )
            ),
        )
    )

    small8 = [column for column in columns if 0 < column.n < 8]
    checks.append(
        AssumptionCheck(
            name="At least 8 numeric values for D'Agostino K²",
            status=("not_applicable" if not eligible else ("warning" if small8 else "passed")),
            detail=(
                "D'Agostino K² unavailable for: " + _titles(small8, with_n=True)
                if small8
                else (
                    "No numeric values are present."
                    if not eligible
                    else "Every non-empty column has at least 8 numeric values."
                )
            ),
        )
    )

    non_positive = [column for column in eligible if column.geometric_mean is None]
    checks.append(
        AssumptionCheck(
            name="Positive values for geometric mean",
            status=(
                "not_applicable" if not eligible else ("warning" if non_positive else "passed")
            ),
            detail=(
                "Geometric mean unavailable for non-positive data in: " + _titles(non_positive)
                if non_positive
                else (
                    "No numeric values are present."
                    if not eligible
                    else "All columns with numeric data are strictly positive."
                )
            ),
        )
    )

    variate = [column for column in columns if column.n >= 2]
    zero_mean = [column for column in variate if column.cv_percent is None]
    checks.append(
        AssumptionCheck(
            name="Nonzero mean for coefficient of variation",
            status=("not_applicable" if not variate else ("warning" if zero_mean else "passed")),
            detail=(
                "CV is undefined because the mean is zero in: " + _titles(zero_mean)
                if zero_mean
                else (
                    "No column has at least 2 numeric values."
                    if not variate
                    else "Every eligible column has a nonzero mean."
                )
            ),
        )
    )

    evaluated = [
        column
        for column in columns
        if column.shapiro_wilk.available or column.d_agostino_k2.available
    ]
    rejected = [
        column.title
        for column in evaluated
        if (
            column.shapiro_wilk.available
            and column.shapiro_wilk.p_value is not None
            and column.shapiro_wilk.p_value < params.alpha
        )
        or (
            column.d_agostino_k2.available
            and column.d_agostino_k2.p_value is not None
            and column.d_agostino_k2.p_value < params.alpha
        )
    ]
    checks.append(
        AssumptionCheck(
            name="Approximately normal data for Grubbs test",
            status=("not_applicable" if not evaluated else ("warning" if rejected else "passed")),
            detail=(
                f"Normality was rejected at alpha = {params.alpha} for: "
                + ", ".join(f'"{title}"' for title in rejected)
                + ". Interpret Grubbs results cautiously."
                if rejected
                else (
                    "No Shapiro-Wilk or D'Agostino test was available."
                    if not evaluated
                    else f"No Shapiro-Wilk or D'Agostino rejection at alpha = {params.alpha}."
                )
            ),
        )
    )
    return checks
