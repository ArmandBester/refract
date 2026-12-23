"""Pooled error terms for repeated-measures simple-effects tests.

The mixed repeated-measures ANOVA has two error terms:

- within-subject residual ``SS_error = sum((y - subject - condition + grand)^2)``
  with degrees of freedom ``(N - a)(b - 1)``;
- between-subjects error ``SS_subjects = b * sum((subject_mean - group_mean)^2)``
  with degrees of freedom ``N - a``.

For pooled-error simple effects and comparisons:

- Factor B effects within Factor A groups and paired comparisons use the pooled
  within-subject error term;
- Factor A effects at each Factor B level and unpaired comparisons use the
  combined pooled within-cells error term ``SS_subjects + SS_error`` with
  degrees of freedom ``b(N - a)``.

Values are expected to be already scaled by the caller. Sums of squares are in
scaled units; callers multiply by ``scale**2`` when reporting them.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

_ERROR_TOLERANCE = 1e-12


@dataclass(frozen=True)
class PooledErrorTerms:
    ss_within: float
    df_within: int
    ss_between: float
    df_between: int

    @property
    def ms_within(self) -> float | None:
        if self.df_within <= 0 or self.ss_within <= 0.0:
            return None
        return self.ss_within / self.df_within

    @property
    def ms_between(self) -> float | None:
        if self.df_between <= 0 or self.ss_between <= 0.0:
            return None
        return self.ss_between / self.df_between


def compute_pooled_error_terms(groups: list[np.ndarray]) -> PooledErrorTerms:
    """Compute pooled mixed-ANOVA error sums of squares from complete groups."""
    a = len(groups)
    b = int(groups[0].shape[1])
    sizes = [int(values.shape[0]) for values in groups]
    n_total = sum(sizes)
    all_values = np.vstack(groups)
    grand = float(np.mean(all_values))
    ss_total = float(np.sum((all_values - grand) ** 2))

    ss_within = 0.0
    ss_subjects = 0.0
    for values in groups:
        group_mean = float(np.mean(values))
        subject_means = np.mean(values, axis=1)
        column_means = np.mean(values, axis=0)
        ss_subjects += b * float(np.sum((subject_means - group_mean) ** 2))
        residuals = values - subject_means[:, None] - column_means[None, :] + group_mean
        ss_within += float(np.sum(residuals**2))

    df_subjects = max(n_total - a, 0)
    df_within = df_subjects * (b - 1)
    df_between = df_subjects * b
    tolerance = _ERROR_TOLERANCE * ss_total
    if df_within <= 0 or ss_within <= tolerance:
        ss_within = 0.0
    ss_between = ss_subjects + ss_within
    if df_between <= 0 or ss_between <= tolerance:
        ss_between = 0.0
    return PooledErrorTerms(
        ss_within=ss_within,
        df_within=df_within,
        ss_between=ss_between,
        df_between=df_between,
    )


__all__ = ["PooledErrorTerms", "compute_pooled_error_terms"]
