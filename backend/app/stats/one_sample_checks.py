"""Assumption checklist for the one-sample t and Wilcoxon analyses."""

from __future__ import annotations

from app.stats.common import AssumptionCheck
from app.stats.one_sample_models import OneSampleColumnResult, OneSampleParams


def _titles(columns: list[OneSampleColumnResult], *, with_n: bool = False) -> str:
    if with_n:
        return ", ".join(f'"{column.title}" (n={column.n})' for column in columns)
    return ", ".join(f'"{column.title}"' for column in columns)


def _numeric_check(columns: list[OneSampleColumnResult]) -> AssumptionCheck:
    non_numeric = [column for column in columns if column.non_numeric > 0]
    return AssumptionCheck(
        name="Numeric data",
        status="warning" if non_numeric else "passed",
        detail=(
            "Non-numeric or non-finite cells were ignored in: "
            + ", ".join(f'"{column.title}" ({column.non_numeric})' for column in non_numeric)
            if non_numeric
            else "All non-empty cells were numeric and finite."
        ),
    )


def _sample_size_check(
    params: OneSampleParams, columns: list[OneSampleColumnResult]
) -> AssumptionCheck:
    if params.test == "t":
        empty = [column for column in columns if column.n == 0]
        small = [column for column in columns if 0 < column.n < 2]
        return AssumptionCheck(
            name="At least 2 numeric values",
            status="failed" if empty else ("warning" if small else "passed"),
            detail=(
                "Columns without enough numeric values: "
                + _titles([column for column in columns if column.n < 2], with_n=True)
                if (empty or small)
                else "Every column has at least 2 numeric values."
            ),
        )

    empty = [column for column in columns if column.n == 0]
    no_differences = [
        column
        for column in columns
        if column.n > 0
        and column.wilcoxon is not None
        and column.wilcoxon.available
        and column.wilcoxon.n_used == 0
    ]
    return AssumptionCheck(
        name="At least 1 nonzero difference",
        status="failed" if empty else ("warning" if no_differences else "passed"),
        detail=(
            "No nonzero differences in: " + _titles(no_differences, with_n=True)
            if no_differences
            else (
                "No numeric values are present."
                if empty
                else "Every column has at least one difference from the null value."
            )
        ),
    )


def _variability_check(
    params: OneSampleParams, columns: list[OneSampleColumnResult]
) -> AssumptionCheck:
    if params.test == "t":
        eligible = [column for column in columns if column.n >= 2]
        constant = [column for column in eligible if column.sd is not None and column.sd == 0]
        return AssumptionCheck(
            name="Nonzero standard deviation",
            status=("not_applicable" if not eligible else ("warning" if constant else "passed")),
            detail=(
                "The t statistic is undefined for constant data in: " + _titles(constant)
                if constant
                else (
                    "No column has at least 2 numeric values."
                    if not eligible
                    else "Every eligible column has nonzero standard deviation."
                )
            ),
        )

    eligible = [column for column in columns if column.n > 0]
    constant = [
        column for column in eligible if column.wilcoxon is not None and column.wilcoxon.n_used == 0
    ]
    return AssumptionCheck(
        name="Nonzero differences",
        status=("not_applicable" if not eligible else ("warning" if constant else "passed")),
        detail=(
            "Every difference is zero in: " + _titles(constant)
            if constant
            else (
                "No numeric values are present."
                if not eligible
                else "Every column has at least one nonzero difference."
            )
        ),
    )


def _distribution_check(
    params: OneSampleParams, columns: list[OneSampleColumnResult]
) -> AssumptionCheck:
    if params.test == "t":
        evaluated = [column for column in columns if column.normality.available]
        rejected = [
            column.title
            for column in evaluated
            if column.normality.p_value is not None and column.normality.p_value < params.alpha
        ]
        return AssumptionCheck(
            name="Approximately normal data",
            status=("not_applicable" if not evaluated else ("warning" if rejected else "passed")),
            detail=(
                f"Shapiro-Wilk rejected normality at alpha = {params.alpha} for: "
                + ", ".join(f'"{title}"' for title in rejected)
                + ". The t test may be unreliable; consider the Wilcoxon test."
                if rejected
                else (
                    "No Shapiro-Wilk test was available."
                    if not evaluated
                    else f"No Shapiro-Wilk rejection at alpha = {params.alpha}."
                )
            ),
        )

    return AssumptionCheck(
        name="Symmetry of differences",
        status="not_applicable",
        detail=(
            "The Wilcoxon signed-rank test assumes differences are symmetrically "
            "distributed around the null value. This cannot be tested automatically; "
            "inspect a histogram or dot plot of the differences."
        ),
    )


def build_checks(
    params: OneSampleParams, columns: list[OneSampleColumnResult]
) -> list[AssumptionCheck]:
    return [
        _numeric_check(columns),
        _sample_size_check(params, columns),
        _variability_check(params, columns),
        _distribution_check(params, columns),
    ]
