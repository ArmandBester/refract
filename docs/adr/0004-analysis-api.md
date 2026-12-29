# ADR 0004: On-demand analysis endpoint convention

- **Status:** Accepted
- **Date:** 2026-12-20 (updated 2026-12-29 for Phase 5 N-way ANOVA comparisons; earlier update 2026-12-29 for Phase 5 N-way ANOVA adjusted means; earlier update 2026-12-29 for Phase 5 N-way ANOVA; updated 2026-12-27 for Phase 4 ROC curves and Bland-Altman plots and Phase 5 Multiple variables tables with logistic regression and PCA; earlier update 2026-12-23 for Phase 2 one-way ANOVA, Tukey HSD, Games-Howell, Tamhane T2, Dunnett, Kruskal-Wallis, Dunn post-hoc, Friedman, Nemenyi, two-way ANOVA, one-way repeated-measures ANOVA, repeated-measures two-way ANOVA, repeated-measures simple effects, and repeated-measures post-hoc pairwise tests)

## Context

Phase 1 slice 2 adds descriptive statistics for Column tables; slice 3 adds one-sample
t/Wilcoxon tests and ROUT outlier detection on the same pattern. Phase 2 slice 11 adds
two-group comparisons, slice 12 adds multiple t tests with multiple-comparison
adjustment on Column and Grouped tables, slice 13 adds ordinary and Welch one-way
ANOVA, slice 14 adds the Kruskal-Wallis omnibus test, slice 15 adds Dunn post-hoc
comparisons, slice 16 adds Tukey HSD post-hoc comparisons, slice 17 adds
Games-Howell post-hoc comparisons for unequal variances, slice 18 adds
Dunnett post-hoc comparisons against a control group, and slice 19 adds
Tamhane T2 post-hoc comparisons for unequal variances on Column and Grouped
tables using the same endpoint convention. Slice 22 adds two-way ANOVA, and
slice 24 adds one-way repeated-measures ANOVA with Mauchly, Greenhouse-Geisser,
and Huynh-Feldt sphericity diagnostics, slice 33 adds repeated-measures
two-way ANOVA (one between-subjects factor and one within-subjects factor) with
sphericity diagnostics on the pooled within-group covariance, and slice 34 adds
repeated-measures simple-effects post-hoc tests (simple main effects and pairwise
comparisons with per-family adjustment), using the same endpoint convention. The table model and
grid are already in place; analysis persistence, content-hash caching, and background
recomputation are planned for later slices. The API needs a stable way for the frontend
to request computed results without moving any statistical logic into TypeScript.

## Decision

- **Route shape:** `POST /api/tables/{table_id}/analyses/<analysis_key>`, with current
  keys   `descriptive`, `one-sample`, `rout`, `two-group`, `multiple-t-tests`,
  `one-way-anova`, `tukey-hsd`, `games-howell`, `tamhane-t2`, `dunnett`,
  `kruskal-wallis`, `friedman`, `nemenyi`, `dunn-posthoc`, `two-way-anova`,
  `repeated-measures-anova`, `repeated-measures-two-way-anova`,
  `repeated-measures-simple-effects`, `repeated-measures-posthoc`,
  `repeated-measures-mixed-model`, `deming-regression`,
  `compare-slopes-intercepts`, `nonlinear-regression`,
  `nonlinear-model-comparison`, `survival`, `cox`, `parts-of-whole`, `roc`,
  `bland-altman`, `logistic-regression`, `poisson-regression`, `pca`,
  `n-way-anova`, `n-way-anova-means`, and `n-way-anova-comparisons`. Each endpoint
  loads the owner-scoped
  table through its project, converts it to the analysis input snapshot, and calls the
  pure compute function. Missing or unowned tables return 404; analysis input errors
  return 422 with a plain-language detail.
- **Request body:** an optional JSON object of the analysis's explicit params model.
  Omitting the body uses the Pydantic defaults, which are echoed in the result (no hidden
  defaults). Invalid params return FastAPI's 422 validation response.
- **Response:** the analysis's full result model, including `table_id`, `table_name`,
  `kind`, echoed `params`, per-column or per-group results, the assumptions checklist,
  and the plain-language summary. Each analysis has its own Pydantic params/result
  models and documentation under `docs/stats/`. Two-group, multiple-t-test,
  one-way-ANOVA, Tukey HSD, Kruskal-Wallis, and Dunn post-hoc results additionally echo
  resolved `groups` (group index, title, column indices) and group summaries; Tukey
  HSD also echoes its pooled ANOVA summary and Bartlett's homogeneity test;
  Games-Howell echoes Bartlett's homogeneity test and per-comparison Welch
  degrees of freedom; Tamhane T2 echoes Bartlett's homogeneity test and
  per-comparison Welch degrees of freedom, signed t statistics, critical t
  values, and Dunn-Sidak adjusted p-values; Dunnett echoes its pooled ANOVA
  summary, Bartlett's homogeneity test, and explicit control group index; two-group
  paired results include paired-row alignment details when applicable;
  repeated-measures ANOVA echoes complete-subject counts, the ANOVA effects table,
  residual normality, and the Mauchly/Greenhouse-Geisser/Huynh-Feldt sphericity
  diagnostics; repeated-measures two-way ANOVA echoes per-group subject counts,
  the between/within ANOVA effects table, cell summaries and marginal means,
  residual normality, and its pooled-covariance sphericity diagnostics with
  corrected p-values for Factor B and the A x B interaction; repeated-measures
  simple effects echo per-group subject counts, the selected error term
  (`separate` or `pooled`), Factor B simple effects within each Factor A group,
  Factor A simple effects at each Factor B level, paired within-group and
  unpaired between-group comparisons with raw and adjusted p-values, confidence
  intervals, effect sizes and intervals, and `rejected` flags; ROC results echo
  all resolved `groups` plus the selected `negative_group` and `positive_group`,
  AUC, DeLong standard error, confidence interval, z statistic and p-value for
  AUC = 0.5, and the ROC curve points (threshold, sensitivity, specificity),
  where `null` thresholds mark `-Inf` and `+Inf`. Bland-Altman results echo the X and
  Y column indices and titles, complete/missing/non-numeric pair counts, bias, SD
  of differences, bias standard error, CI, t, df and p-value, limits of agreement
  and their CIs, the proportional bias regression (availability, slope,
  intercept, slope standard error, slope CI, t, df, p-value), points (pair mean
  and difference `Y - X`), notes, checks, and a summary. Logistic regression echoes
  the selected outcome column and levels (reference and event), selected predictor
  columns with coding (`numeric` or `categorical`), levels and reference levels,
  rows used/excluded, event counts, residual degrees of freedom, coefficients (log
  odds, standard error, z, p-value, confidence interval, odds ratio and its
  interval), log-likelihoods, deviances, AIC, McFadden R squared, and the overall
  likelihood-ratio test. Poisson regression echoes the selected outcome column with
  its minimum and maximum count, selected predictor columns with coding (`numeric`
  or `categorical`), levels and reference levels, rows used/excluded, outcome total
  and zero-count rows, residual degrees of freedom, coefficients (log rate ratio,
  standard error, z, p-value, confidence interval, incidence rate ratio and its
  interval), log-likelihoods, deviances, AIC, McFadden R squared, and the overall
  likelihood-ratio test. PCA echoes the selected columns, rows used/excluded, variable
  means and sample standard deviations, positive-component eigenvalues, variance
  proportions and cumulative proportions, Kaiser and parallel-analysis retention flags
  and counts, parallel-analysis thresholds with replicates, percentile and seed,
  loadings and scores for the reported components, and scree, loading, and biplot
  figures. PCA uses correlation matrices only; parallel analysis has an explicit
  row-column-replicate work limit of 50,000,000 cells. N-way ANOVA echoes the response
  column, factors with levels and marginal means, rows used/excluded, observed cell
  summaries, all main effects and interactions in Type I order with partial eta
  squared, residual and total rows, residual normality, and homogeneity. N-way ANOVA
  adjusted means echo factors, margins, rows used/excluded, residual df and residual
  mean square, and one adjusted-mean row per margin level combination with estimate,
  standard error, df, plain confidence limits, availability, and a note. N-way ANOVA
  comparisons echo factors, comparison requests, rows used/excluded, residual df and
  residual mean square, adjustment summary, and one row per pairwise or simple-effect
  comparison with difference, standard error, df, t, raw and Holm adjusted p-values,
  plain confidence limits, availability, and a note.
- **Persistence:** analysis endpoints still compute on demand and do not persist results.
  Slice 57 adds explicit saved analysis snapshots through `/api/tables/{table_id}/saved-analyses`
  and `/api/saved-analyses/{id}` using a table content fingerprint and the same pure compute
  functions (ADR 0008). Later slices may add content-hash caching and background invalidation
  updates.
- **Frontend:** for Column tables the table page renders descriptive, one-sample,
  two-group, multiple-t-test, one-way-ANOVA, Tukey HSD,   Games-Howell, Tamhane T2, Dunnett,   Kruskal-Wallis, Friedman, Nemenyi, Dunn post-hoc,
  volcano graph, ROUT, ROC graph, and ROC analysis panels. Survival tables render a survival graph panel,
  Kaplan-Meier and log-rank panel, and Cox proportional-hazards panel. Parts-of-whole
  tables render a pie graph panel and a parts-of-whole analysis panel. Grouped tables render a grouped graph panel,
  two-group, multiple-t-test, one-way-ANOVA, Tukey HSD, Games-Howell, Tamhane T2,
  Dunnett, Kruskal-Wallis, Friedman, Nemenyi, repeated-measures ANOVA,
  repeated-measures two-way ANOVA, repeated-measures simple effects,
  repeated-measures post-hoc, Dunn post-hoc,
  ROC graph, ROC analysis, and volcano graph panels. XY tables render simple linear regression, Deming
  regression, compare slopes and intercepts, nonlinear regression, nonlinear model
  comparison, global nonlinear model comparison, and XY graph panels, plus
  Bland-Altman graph and analysis panels when the table has exactly one X and one
  Y column. Multiple variables tables render a logistic regression panel where the
  user chooses the outcome, predictors, and reference levels, a Poisson regression
  panel where the user chooses the count outcome, predictors, and reference levels,
  an N-way ANOVA panel
  where the user chooses the response, 2 to 5 ordered factors, and alpha, adjusted
  means and comparisons panels where the user chooses the response, factors, margins,
  and comparison requests, and a PCA panel where the user chooses columns, reported
  components, and parallel-analysis options. Each panel calls its
  endpoint through TanStack Query after
  each successful save revision and when the user submits explicit analysis options.
  The frontend only renders returned values; it never computes statistics.

## Consequences

- The frontend and future graph specs consume a single backend-owned result schema.
- Survival tables allow optional group and covariate columns after the event
  column. Kaplan-Meier ignores covariates; Cox regression uses all group and
  covariate columns with first-seen reference levels. Parts-of-whole tables have a
  label column first and one non-negative numeric value column; the analysis has no
  options and reports each slice's proportion and percent of the total. ROC
  analysis runs on Column and Grouped tables and compares a positive (case) group
  with a negative (control) group; higher values indicate the positive group.
  Bland-Altman analysis runs on XY tables with exactly one X (reference) and one
  Y (comparison) column; the difference is fixed as `Y - X`. Logistic regression
  runs on `multiple_variables` tables and requires explicit reference levels for
  categorical columns. Poisson regression runs on `multiple_variables` tables with a
  non-negative count outcome and explicit reference levels for categorical
  predictors. N-way ANOVA runs on `multiple_variables` tables with 2 to 5
  ordered factor columns, all interactions, Type I sequential sums of squares, and
  partial eta squared. N-way ANOVA adjusted means use proportional weights and plain
  confidence intervals, and report non-estimable means as unavailable rows. N-way
  ANOVA comparisons report pairwise and simple-effect comparisons with Holm adjustment
  within each by group, plain confidence intervals, and unavailable rows for
  non-estimable contrasts. PCA runs
  on `multiple_variables` tables with correlation PCA,
  reports Kaiser and Horn parallel-analysis retention side by side, and uses the raw
  score plus unit-loading distance biplot.
- Analysis endpoints are automatically owner-scoped via the existing table lookup.
- Recomputation is synchronous for Phase 1 table sizes (≤10,000 rows); the jobs layer
  with timeouts/memory limits will take over when slower analyses arrive.
- Changing the route to a project-scoped analyses resource later would require a
  backward-compatible alias or an ADR; the current shape keeps the table snapshot as
  the natural input.
