"""Assumption checklist for two-group comparisons."""

from __future__ import annotations

from app.stats.common import AssumptionCheck, CheckStatus, NormalityTest
from app.stats.two_group_models import TwoGroupResult


def _names(titles: list[str]) -> str:
    return ", ".join(f'"{title}"' for title in titles)


def _numeric_check(result: TwoGroupResult) -> AssumptionCheck:
    total = result.group_a.non_numeric + result.group_b.non_numeric
    return AssumptionCheck(
        name="Numeric data",
        status="warning" if total > 0 else "passed",
        detail=(
            "Non-numeric or non-finite cells were ignored: "
            f'"{result.group_a.title}" ({result.group_a.non_numeric}), '
            f'"{result.group_b.title}" ({result.group_b.non_numeric}).'
            if total > 0
            else "All non-empty cells in both groups were numeric and finite."
        ),
    )


def _sample_size_check(result: TwoGroupResult) -> AssumptionCheck:
    test_name = result.params.test
    if result.paired is not None:
        pairs = result.paired.pairs_used
        required = 2 if test_name == "paired_t" else 1
        if test_name == "paired_t":
            name = "At least 2 complete pairs"
        else:
            name = "At least 1 complete pair"
        status: CheckStatus = (
            "failed" if pairs == 0 else ("warning" if pairs < required else "passed")
        )
        if pairs < required:
            detail = (
                f"Only {pairs} complete pair(s) were available; {required} are required "
                f"for the {test_name.replace('_', ' ')} test."
            )
        else:
            detail = f"{pairs} complete pair(s) were used after excluding unpaired rows."
        return AssumptionCheck(name=name, status=status, detail=detail)

    n_a = result.group_a.n
    n_b = result.group_b.n
    if test_name in {"student_t", "welch_t"}:
        name = "At least 2 numeric values per group"
        status = (
            "failed" if n_a == 0 or n_b == 0 else ("warning" if n_a < 2 or n_b < 2 else "passed")
        )
        if status == "passed":
            detail = "Both groups have at least 2 numeric values."
        else:
            detail = (
                f'Group sizes are "{result.group_a.title}" (n = {n_a}) and '
                f'"{result.group_b.title}" (n = {n_b}); at least 2 are required per group.'
            )
        return AssumptionCheck(name=name, status=status, detail=detail)

    name = "At least 1 numeric value per group"
    status = "failed" if n_a == 0 or n_b == 0 else "passed"
    detail = (
        f'Group sizes are "{result.group_a.title}" (n = {n_a}) and '
        f'"{result.group_b.title}" (n = {n_b}); at least 1 is required per group.'
    )
    return AssumptionCheck(name=name, status=status, detail=detail)


def _variability_check(result: TwoGroupResult) -> AssumptionCheck:
    test_name = result.params.test
    test = result.test
    if test_name in {"student_t", "welch_t"}:
        name = "Nonzero variability"
        if test.available:
            return AssumptionCheck(
                name=name,
                status="passed",
                detail="Both groups have nonzero variability and the standard error is positive.",
            )
        if result.group_a.n >= 2 and result.group_b.n >= 2:
            return AssumptionCheck(
                name=name,
                status="warning",
                detail=(
                    f"The t statistic is unavailable: {test.note or 'standard error is zero'}."
                ),
            )
        return AssumptionCheck(
            name=name,
            status="not_applicable",
            detail="At least 2 numeric values per group are needed to assess variability.",
        )
    if test_name == "paired_t":
        name = "Nonzero variability of paired differences"
        if test.available:
            return AssumptionCheck(
                name=name,
                status="passed",
                detail="Paired differences have nonzero standard deviation.",
            )
        if result.paired is not None and result.paired.pairs_used >= 2:
            return AssumptionCheck(
                name=name,
                status="warning",
                detail=(
                    "The paired t statistic is unavailable: "
                    f"{test.note or 'differences have zero variance'}."
                ),
            )
        return AssumptionCheck(
            name=name,
            status="not_applicable",
            detail="At least 2 complete pairs are needed to assess paired variability.",
        )
    if test_name == "wilcoxon":
        name = "Nonzero paired differences"
        if test.available and (test.n_used or 0) > 0:
            return AssumptionCheck(
                name=name,
                status="passed",
                detail="At least one nonzero paired difference is available.",
            )
        if test.available:
            return AssumptionCheck(
                name=name,
                status="warning",
                detail="All paired differences are zero; the signed-rank test has no power.",
            )
        return AssumptionCheck(
            name=name,
            status="failed",
            detail=f"Wilcoxon test unavailable: {test.note or 'insufficient data'}.",
        )
    if test_name == "mann_whitney":
        name = "Nonzero rank variability"
        if test.available:
            detail = (
                "Ties are present; the exact conditional p-value uses mid-ranks and the "
                "normal approximation (including the confidence interval) includes a tie "
                "correction."
                if test.ties
                else "No tied values were observed between the two groups."
            )
            return AssumptionCheck(name=name, status="passed", detail=detail)
        return AssumptionCheck(
            name=name,
            status="warning",
            detail=(
                "Mann-Whitney test unavailable: "
                f"{test.note or 'all observations are tied or have zero variance'}."
            ),
        )

    name = "No ties for exact Kolmogorov-Smirnov"
    if test.available and test.ties:
        return AssumptionCheck(
            name=name,
            status="warning",
            detail=(
                "Tied values are present; the asymptotic p-value is used because the exact "
                "continuous-distribution null distribution assumes no ties."
            ),
        )
    return AssumptionCheck(
        name=name,
        status="passed" if test.available else "not_applicable",
        detail=(
            "No tied values were observed."
            if test.available
            else "Kolmogorov-Smirnov test is unavailable."
        ),
    )


def _normality_check(
    title: str, normality: NormalityTest, alpha: float, *, subject: str
) -> AssumptionCheck:
    name = f"Approximately normal {subject}"
    if not normality.available:
        return AssumptionCheck(
            name=name,
            status="not_applicable",
            detail=normality.note or "Shapiro-Wilk normality test is not available.",
        )
    rejected = normality.p_value is not None and normality.p_value < alpha
    return AssumptionCheck(
        name=name,
        status="warning" if rejected else "passed",
        detail=(
            f"Shapiro-Wilk rejected normality at alpha = {alpha} for {title}; the "
            "parametric t test may be unreliable, so consider a rank-based or "
            "distribution-free test."
            if rejected
            else f"Shapiro-Wilk did not reject normality at alpha = {alpha} for {title}."
        ),
    )


def _distribution_check(result: TwoGroupResult) -> AssumptionCheck:
    test_name = result.params.test
    alpha = result.params.alpha
    if test_name in {"student_t", "welch_t"}:
        evaluated: list[tuple[str, NormalityTest]] = [
            (result.group_a.title, result.group_a.normality),
            (result.group_b.title, result.group_b.normality),
        ]
        available = [item for item in evaluated if item[1].available]
        rejected_titles = [
            title
            for title, normality in evaluated
            if normality.available and normality.p_value is not None and normality.p_value < alpha
        ]
        if not available:
            return AssumptionCheck(
                name="Approximately normal data",
                status="not_applicable",
                detail="No Shapiro-Wilk normality test was available for either group.",
            )
        if rejected_titles:
            return AssumptionCheck(
                name="Approximately normal data",
                status="warning",
                detail=(
                    f"Shapiro-Wilk rejected normality at alpha = {alpha} for: "
                    f"{_names(rejected_titles)}. The t test may be unreliable; consider "
                    "the Mann-Whitney U test."
                ),
            )
        return AssumptionCheck(
            name="Approximately normal data",
            status="passed",
            detail=f"No Shapiro-Wilk rejection at alpha = {alpha} in either group.",
        )
    if test_name == "paired_t":
        assert result.paired is not None
        return _normality_check(
            f'paired differences ("{result.group_a.title}" - "{result.group_b.title}")',
            result.paired.normality,
            alpha,
            subject="paired differences",
        )
    if test_name == "mann_whitney":
        return AssumptionCheck(
            name="Similar distribution shapes",
            status="not_applicable",
            detail=(
                "The Mann-Whitney U test assumes observations are independent and compares "
                "distributions; if the two distributions have different shapes, the test "
                "does not isolate a difference in medians. Inspect both distributions."
            ),
        )
    if test_name == "wilcoxon":
        return AssumptionCheck(
            name="Symmetry of paired differences",
            status="not_applicable",
            detail=(
                "The Wilcoxon signed-rank test assumes paired differences are symmetrically "
                "distributed. This cannot be tested automatically; inspect a histogram or "
                "dot plot of the paired differences."
            ),
        )
    return AssumptionCheck(
        name="Continuous distributions",
        status="not_applicable",
        detail=(
            "The two-sample Kolmogorov-Smirnov test compares the full distributions; "
            "observations should be independent and the exact null distribution assumes "
            "continuous data with no ties."
        ),
    )


def _design_check(result: TwoGroupResult) -> AssumptionCheck:
    if result.paired is not None:
        return AssumptionCheck(
            name="Independent paired observations",
            status="not_applicable",
            detail=(
                "Paired tests assume each row is a matched pair and pairs are independent of "
                "one another. Pairing is taken from table row order; verify it matches the "
                "experimental design."
            ),
        )
    return AssumptionCheck(
        name="Independent observations",
        status="not_applicable",
        detail=(
            "Unpaired tests assume observations are independent within and between groups. "
            "This cannot be tested automatically; verify it matches the experimental design."
        ),
    )


def build_checks(result: TwoGroupResult) -> list[AssumptionCheck]:
    checks = [
        _numeric_check(result),
        _sample_size_check(result),
        _variability_check(result),
        _distribution_check(result),
        _design_check(result),
    ]
    if result.params.test == "mann_whitney":
        checks.insert(
            3,
            AssumptionCheck(
                name="Ties handling",
                status="passed",
                detail=(
                    "Ties are handled with average mid-ranks, an exact conditional "
                    "distribution over the observed mid-ranks, and a tie-corrected normal "
                    "approximation for the confidence interval."
                    if result.test.ties
                    else "No ties were observed; the exact distribution and exact "
                    "order-statistic confidence interval are used when both groups have "
                    "fewer than 50 values."
                ),
            ),
        )
    return checks
