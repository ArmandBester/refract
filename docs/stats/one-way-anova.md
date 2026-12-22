# One-way ANOVA

Analysis key: `one-way-anova`

- Code: `backend/app/stats/one_way_anova.py` (group resolution, scaling,
  ordinary/Welch omnibus tests, Bartlett's test, and orchestration),
  `one_way_anova_models.py` (Pydantic models), `one_way_anova_checks.py`
  (assumption checklist), and `one_way_anova_summary.py` (plain-language summary).
  Group resolution and pooled parsing reuse `backend/app/stats/grouping.py`.
- API: `POST /api/tables/{table_id}/analyses/one-way-anova` with an optional JSON
  body of explicit options; returns the full result, including echoed `params`. See
  ADR 0004.
- Scope: Column tables and Grouped tables. XY and other kinds return HTTP 422.
  Repeated-measures ANOVA is not part of this analysis yet;
  Tukey HSD post-hoc comparisons are documented in `docs/stats/tukey-hsd.md` and
  Games-Howell post-hoc comparisons in `docs/stats/games-howell.md`, Tamhane T2
  post-hoc comparisons in `docs/stats/tamhane-t2.md`, and Dunnett comparisons
  against a control group in `docs/stats/dunnett.md`. Results are computed on
  demand and are not persisted or cached yet.

## Parameters

Every option is an explicit Pydantic field, validated by the API and echoed in
`result.params`:

| Parameter | Default | Constraints / choices | Meaning |
| --- | --- | --- | --- |
| `test` | `"ordinary"` | `"ordinary"`, `"welch"`, `"brown_forsythe"` | Equal-variance (ordinary), Welch, or Brown-Forsythe one-way ANOVA |
| `alpha` | `0.05` | `0 < x < 1` | Rejection threshold for the omnibus test and Shapiro-Wilk/Bartlett warnings |

## Groups and data preparation

- **Column tables:** each column is one group in column order; a blank title falls
  back to `Column N` as in descriptive statistics.
- **Grouped tables:** columns sharing a non-blank `group` header are pooled replicate
  columns of one group in first-appearance order; each ungrouped column is its own
  group. These are the shared rules used by Grouped graphs and two-group comparisons.
- **Resolved groups:** groups are resolved from the whole table and echoed in
  `result.groups` (`group_index`, `title`, `column_indices`). There is no separate
  group-selection parameter yet; all resolved groups are compared.
- **Parsing and scaling:** each group's columns are parsed with the shared column
  parser (`column_data.py`): cells are trimmed, empty cells count as `missing`, and
  non-numeric/non-finite cells count as `non_numeric`; both are ignored. All numeric
  values are divided by a power of two near the maximum absolute value before
  computation, preserving ties and exact zeros while keeping extreme finite values
  finite. Group means/SDs/medians and sums of squares are multiplied back afterwards;
  dimensionless statistics, p-values, and effect sizes are unchanged.

Group summaries report `group_index`, `title`, `column_indices`, `n`, `missing`,
`non_numeric`, mean, sample SD (`ddof = 1`), median, Shapiro-Wilk normality, and notes.
Both tests require at least two groups and at least two numeric values in every group;
otherwise the omnibus test is returned with `available = false`, numeric fields `null`,
and a plain-language `note`. Every numeric output is finite or `null`, so results
serialize as strict JSON.

## Ordinary one-way ANOVA

For `k` groups with counts `n_i`, means `m_i`, and grand mean
`m = sum(n_i m_i) / N` where `N = sum(n_i)`:

- `SS_between = sum_i n_i (m_i - m)^2`, with `df1 = k - 1`
- `SS_within = sum_i sum_j (x_ij - m_i)^2`, with `df2 = N - k`
- `SS_total = SS_between + SS_within`
- `MS_between = SS_between / df1`, `MS_within = SS_within / df2`
- `F = MS_between / MS_within`
- `p = P(F_{df1, df2} >= F)` (upper tail of the F distribution)

If `MS_within` is zero or not positive (for example all groups are constant), the F
statistic is undefined; the result is `available = false` with a note and null
statistics. The omnibus test requires at least two numeric values in every group even
when the residual degrees of freedom would be positive.

Effect sizes use the standard sums-of-squares decomposition:

- `eta^2 = SS_between / SS_total` (reported when `SS_total > 0`)
- `omega^2 = (SS_between - df1 * MS_within) / (SS_total + MS_within)` (reported when
  the denominator is positive)

The output includes `statistic`, `df1`, `df2`, `p_value`, `ss_between`, `ss_within`,
`ss_total`, `ms_between`, `ms_within`, `eta_squared`, and `omega_squared`.

## Welch one-way ANOVA

Welch's heteroscedastic one-way test (Welch, 1951) uses group weights
`w_i = n_i / s_i^2` with sample variances `s_i^2`:

- `W = sum_i w_i`, weighted mean `m_w = sum_i w_i m_i / W`
- `A = sum_i w_i (m_i - m_w)^2 / (k - 1)`
- `B = 1 + (2 (k - 2) / (k^2 - 1)) * sum_i (1 - w_i / W)^2 / (n_i - 1)`
- `F = A / B`, `df1 = k - 1`, `df2 = (k^2 - 1) / (3 * sum_i (1 - w_i / W)^2 / (n_i - 1))`
- `p = P(F_{df1, df2} >= F)`

This matches base R `oneway.test(..., var.equal = FALSE)`. Welch ANOVA requires
nonzero variance in every group; if any variance is zero or any group has `n < 2`, the
result is `available = false` with a note. Sparse sums-of-squares fields
(`ss_between`, `ss_within`, `ss_total`, `ms_between`, `ms_within`) are `null` because
they are not part of the Welch statistic. `eta_squared` is reported descriptively from
the ordinary sums-of-squares decomposition, while `omega_squared` is `null` with a
note because that omega-squared estimator is tied to the equal-variance F test.

## Brown-Forsythe one-way ANOVA

Brown-Forsythe F* (Brown and Forsythe, 1974) is another heteroscedastic
one-way test. It keeps the ordinary between-group sum of squares in the
numerator but rescales the denominator using group variances weighted by
`1 - n_i / N`:

- `N = sum_i n_i`, grand mean `m = sum_i n_i m_i / N`
- `F* = sum_i n_i (m_i - m)^2 / sum_i (1 - n_i / N) s_i^2`
- `df1 = k - 1`
- `c_i = (1 - n_i / N) s_i^2 / sum_j (1 - n_j / N) s_j^2`
- `df2 = 1 / sum_i c_i^2 / (n_i - 1)`
- `p = P(F_{df1, df2} >= F*)`

This matches the standard Brown-Forsythe F* formula and the `bf.test`
implementation in R's `onewaytests` package. Like Welch ANOVA, Brown-Forsythe
ANOVA requires at least two numeric values in every group. A zero-variance group
by itself does not make the test unavailable; the result is `available = false`
only when a variance is non-finite or the denominator or degrees of freedom are
not positive. Sparse sums-of-squares fields are `null`.
`eta_squared` is reported descriptively from the ordinary sums-of-squares
decomposition, while `omega_squared` is `null` with a note.

## Homogeneity of variance (Bartlett's test)

Bartlett's test is always computed when every group has at least two values and
nonzero finite variance, regardless of the selected `test`. Let `N = sum n_i` and
pooled variance `s_p^2 = sum_i (n_i - 1) s_i^2 / (N - k)`:

- `statistic = ((N - k) ln s_p^2 - sum_i (n_i - 1) ln s_i^2) /
  (1 + (1 / (3 (k - 1))) * (sum_i 1 / (n_i - 1) - 1 / (N - k)))`
- `df = k - 1`
- `p = P(chi^2_{df} >= statistic)`

This matches base R `bartlett.test`. The `homogeneity` object reports `available`,
`statistic`, `df`, `p_value`, and a `note` when unavailable. For ordinary ANOVA the
checklist warns when Bartlett rejects at `alpha` and suggests Welch ANOVA; for Welch
and Brown-Forsythe ANOVA the test is reported for reference and the homogeneity
assumption is marked `not_applicable` because those tests do not assume equal
variances.

## Assumption checklist

Every result includes `checks` with statuses `passed`, `warning`, `failed`, or
`not_applicable` and a plain-language detail:

- **Numeric data** — warning when any group has ignored non-numeric/non-finite cells,
  listing the affected groups and counts.
- **At least 2 numeric values per group** — failed when a group has `n = 0`, warning
  when any group has `n = 1`.
- **Nonzero variability** — passed when the selected omnibus test is computable;
  warning with the omnibus note when group variance or the ANOVA denominator is
  zero/not positive.
- **Approximately normal data** — Shapiro-Wilk per group (`n >= 3` and non-constant);
  warning when any testable group rejects normality at `alpha`, suggesting a rank-based
  or distribution-free approach.
- **Homogeneity of variance** — ordinary ANOVA: passed/warning based on Bartlett at
  `alpha`; Welch ANOVA: `not_applicable` with Bartlett's p-value reported for reference.
- **Independent observations** — always `not_applicable`, with guidance to verify the
  design; repeated-measures designs are not supported yet.

The plain-language `summary` reports group summaries, the test statistic/df/p-value and
omnibus decision at `alpha`, effect sizes (noting omega squared is not defined for
Welch), Bartlett's result, Shapiro-Wilk normality warnings, and ignored non-numeric
cell counts.

## References and validation

- Fisher, R. A. (1925). *Statistical Methods for Research Workers*. Oliver and Boyd.
- Welch, B. L. (1951). "On the comparison of several mean values: an alternative
  approach." *Biometrika* 38(3/4), 330–336.
- Brown, M. B., & Forsythe, A. B. (1974). "The small sample behavior of some
  statistics which test the equality of several means." *Technometrics* 16(1),
  129–132.
- Bartlett, M. S. (1937). "Properties of sufficiency and statistical tests."
  *Proceedings of the Royal Society A* 160(901), 268–282.
- Hays, W. L. (1963). *Statistics for Psychologists*. Holt, Rinehart and Winston.
- Cohen, J. (1988). *Statistical Power Analysis for the Behavioral Sciences* (2nd ed.).
- Olejnik, S., & Algina, J. (2003). "Generalized eta and omega squared statistics:
  measures of effect size for some common research designs." *Psychological Methods*
  8(4), 434–447.

Golden data lives in `backend/tests/golden/one_way_anova/`: `input.csv` has 12 columns
covering separated means, wide-variance data, mixed/missing/non-numeric cells, a
single-value column, and constant columns. `generate.R` uses base R 4.6.2 (`aov`,
`oneway.test`, `bartlett.test`, `shapiro.test`) and computes eta/omega squared from the
sums-of-squares decomposition. Committed `expected.json` has 16 cases spanning:

- ordinary, Welch, and Brown-Forsythe ANOVA on Column and Grouped tables
  (replicate pooling);
- two, three, and four groups, `alpha` values 0.01 and 0.05;
- mixed/missing/non-numeric cells, single-value unavailable cases, and a
  zero-variance group that remains available for Brown-Forsythe;
- unavailable branches for ordinary/Welch single-value groups and Welch zero
  variance.

Regenerate with:

```sh
Rscript backend/tests/golden/one_way_anova/generate.R
```

`backend/tests/golden/test_one_way_anova_golden.py` compares resolved groups, group
summaries, normality tests, every omnibus field, Bartlett's test, and checklist/summary
presence against R with tolerance `rel = 1e-7`, `abs = 1e-9` (exact for counts,
booleans, titles, and availability).
`backend/tests/unit/test_one_way_anova.py` covers defaults, known hand-calculated
values, SciPy Welch agreement, Grouped pooling, blank titles, wrong kinds, unavailable
branches, alpha effects on checks, scale invariance, extreme/tiny values, group-order
invariance, Hypothesis finite/JSON properties, and checklist/summary content.
`backend/tests/api/test_analyses.py` covers defaults/echo, validation errors, wrong
kinds, too-few-groups, grouped flows, recomputation after edits, and owner scoping.

### Known differences and conventions

- **Minimum group size:** every group must have at least two numeric values even if
  the total residual degrees of freedom would be positive (for example one group with
  `n = 1`); such cases return `available = false` with a note rather than an F test.
- **Welch effect sizes:** `eta_squared` is descriptive from the ordinary sums of
  squares; `omega_squared` is `null` because the equal-variance omega-squared formula
  does not apply to Welch ANOVA.
- **Bartlett's test:** always computed and reported for reference, but only used for
  the ordinary ANOVA homogeneity check; Welch ANOVA's checklist marks equal variance
  `not_applicable`.
- **Extreme values:** power-of-two scaling keeps computations finite; a true sums-of-
  squares or measure outside double-precision range becomes `null` rather than
  non-finite JSON, and F/p-values remain dimensionless finite or `null`.
- **Deferred:** repeated-measures ANOVA and interaction designs are separate slices
  and not included here. Tukey HSD post-hoc comparisons
  are in `docs/stats/tukey-hsd.md`, Games-Howell post-hoc comparisons in
  `docs/stats/games-howell.md`, Tamhane T2 in `docs/stats/tamhane-t2.md`, and
  Dunnett comparisons against a control group in `docs/stats/dunnett.md`; other
  post-hoc methods are later slices.
