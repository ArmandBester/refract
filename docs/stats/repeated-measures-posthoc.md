# Repeated-measures post-hoc pairwise tests

Analysis key: `repeated-measures-posthoc`

- Code: `backend/app/stats/repeated_measures_posthoc.py` (group resolution, scaling,
  comparisons, and orchestration), shared `p_adjust.py` (Bonferroni, Holm,
  Benjamini-Hochberg, and Benjamini-Krieger-Yekutieli adjustments),
  `repeated_measures_posthoc_models.py` (Pydantic models),
  `repeated_measures_posthoc_checks.py` (assumption checklist), and
  `repeated_measures_posthoc_summary.py` (plain-language summary). Each
  comparison uses the validated `paired_t` engine in `two_group_tests.py`.
- API: `POST /api/tables/{table_id}/analyses/repeated-measures-posthoc` with an
  optional JSON body of explicit options; returns the full result, including
  echoed `params`. See ADR 0004.
- Scope: Grouped tables only. Each resolved group must be exactly one column
  (one condition), with one row per subject or matched block. Column, XY, and
  other table kinds return HTTP 422. Results are computed on demand and are not
  persisted or cached yet.

## Parameters

Every option is an explicit Pydantic field, validated by the API and echoed in
`result.params`:

| Parameter | Default | Constraints / choices | Meaning |
| --- | --- | --- | --- |
| `alternative` | `"two-sided"` | `"two-sided"`, `"less"`, `"greater"` | Alternative hypothesis for `condition_a - condition_b` |
| `confidence_level` | `0.95` | `0 < x < 1` | Confidence level for unadjusted mean-difference intervals |
| `alpha` | `0.05` | `0 < x < 1` | Rejection threshold for raw and adjusted p-values and Shapiro-Wilk warnings |
| `adjustment` | `"holm"` | `"holm"`, `"bonferroni"`, `"benjamini_hochberg"`, `"benjamini_krieger_yekutieli"` | Multiple-comparison p-value adjustment |

## Groups and comparison order

- **Grouped tables only:** groups are resolved from the whole table with the
  shared rules in `app/stats/grouping.py`. A group that pools replicate columns
  returns HTTP 422, because repeated-measures post-hoc tests need one column per
  condition.
- **Comparison order:** all pairs `(i, j)` with `i < j` in group order. Each
  comparison is `group_a - group_b`.

## Data preparation and scaling

Rows are subjects (or matched blocks). Each condition column is parsed with the
shared column parser (`column_data.py`): cells are trimmed, empty cells count as
`missing`, and non-numeric/non-finite cells count as `non_numeric`; both are
ignored. Group summaries report `n`, missing and non-numeric counts, mean,
sample SD (`ddof = 1`), median, Shapiro-Wilk normality, and notes. As in other
paired analyses, all numeric values for a comparison are divided by a power of
two near the maximum absolute value before computation, preserving ties and
exact zeros. Location estimates and interval bounds are multiplied back
afterwards; dimensionless statistics, p-values, and effect sizes are unchanged.
Every numeric output is finite or `null`, so results serialize as strict JSON.

Each comparison uses only rows where both condition cells are numeric and
finite (pairwise deletion). It requires at least two complete pairs.

## Per-comparison statistics

For comparison `A - B` with `n` complete pairs and differences `d_i = a_i - b_i`:

- `mean_difference = mean(d_i)`
- `sd = sd(d_i, ddof = 1)`
- `t = mean_difference / (sd / sqrt(n))`
- `df = n - 1`
- p-values from Student's t distribution with `df` and the requested
  `alternative`.
- Confidence interval for the mean difference at `confidence_level`, using the
  same one-sided/two-sided rules as other t tests.
- Cohen's d: `mean_difference / sd`.

These match base R `t.test(x, y, paired = TRUE)`.

## Multiple-comparison adjustment

P-values are adjusted across the available comparison family with the selected
method. Holm and Bonferroni control the family-wise error rate; Benjamini-
Hochberg and Benjamini-Krieger-Yekutieli control the false discovery rate.
`result.adjustment` reports the method, total comparisons, family size, raw
rejections, and adjusted rejections. Confidence intervals are per-comparison
intervals and are not adjusted for multiplicity.

## Assumption checklist and summary

The checklist covers numeric data, complete pairs, approximately normal data
(Shapiro-Wilk per condition), multiple-comparison control, and the
independent-subjects design. The design check cannot be tested automatically;
it reminds the user that rows must be independent subjects and each condition
must be one column. The summary reports group summaries, comparison counts,
raw and adjusted rejections, the smallest adjusted p-value, unavailable
comparisons, normality warnings, and the unadjusted confidence level.

## API and frontend

- Endpoint: `POST /api/tables/{table_id}/analyses/repeated-measures-posthoc`
  with an optional JSON body containing `alternative`, `confidence_level`,
  `alpha`, and `adjustment`.
- Backend modules: `app/stats/repeated_measures_posthoc.py`,
  `repeated_measures_posthoc_models.py`, `repeated_measures_posthoc_checks.py`,
  and `repeated_measures_posthoc_summary.py`.
- Frontend: `RepeatedMeasuresPosthocPanel.tsx` and
  `RepeatedMeasuresPosthocResultView.tsx` render on Grouped table pages. The
  frontend only displays backend values.

## Validation

- Golden fixture: `backend/tests/golden/repeated_measures_posthoc/` with
  `input.csv`, base R `generate.R`, committed `expected.json`, and
  `test_repeated_measures_posthoc_golden.py`. Cases cover three and four
  conditions, two conditions, missing and non-numeric rows, and different
  adjustment methods.
- The R generator computes paired t tests with base R `t.test(..., paired = TRUE)`
  and adjusts p-values with `p.adjust` (holm, bonferroni, BH) or the published
  two-stage BKY procedure.
- Unit tests: `backend/tests/unit/test_repeated_measures_posthoc.py` covers
  defaults, paired-t equivalence, scale/translation/row-order invariance,
  input errors, unavailable comparisons, mixed cells, alpha decisions, strict
  JSON, and Hypothesis finite bounds.
- API tests: `backend/tests/api/test_analyses.py` covers defaults,
  validation, recomputation, and owner scoping.

## Known differences and limitations

- Pairwise deletion is used per comparison; rows missing in one condition are
  still used for other comparisons.
- Only paired t tests are implemented; paired Wilcoxon is not included.
- No corrected confidence intervals for multiplicity.
- Only one within-subject factor.
