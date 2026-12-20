## 4. Feature roadmap (from the Prism feature list)

Prism organizes data into eight table types: Column, XY, Grouped, Contingency, Survival, Parts of whole, Multiple variables, and Nested. The roadmap below adds them in the order that gives a usable product soonest. Each phase has acceptance criteria the agent must satisfy.

### Phase 0: Foundations

- **Scope:** repo scaffold, multi-stage Dockerfile, compose.yaml (app plus Postgres), CI (ruff, mypy, pytest, frontend lint and build), health endpoint, both auth modes, project CRUD, ADR folder.
- **Spike:** compare Glide Data Grid and react-datasheet-grid. Test: paste a range from Excel, keyboard navigation, 2,000+ virtualized columns, editable headers, replicate sub-columns, undo/redo. Verify that AG Grid Community’s clipboard-range support is sufficient before ruling it in or out (range clipboard has been an Enterprise feature). Avoid libraries with non-open-source licenses. Record the decision as an ADR.
- **Acceptance:** from a fresh clone, `docker compose up` lets you register and log in (multi\_user) or land in the app (single\_user), create a project, and reopen it. CI is green.

### Phase 1: Column, XY, and Grouped tables; descriptive statistics; first graphs

- Data entry grid with paste from Excel, CSV import, and replicates (side-by-side subcolumns, or mean/SD/N input).
- Column statistics: min, max, quartiles, mean, SD, SEM, CI, CV, skewness, kurtosis, geometric mean, frequency distributions, normality tests (Shapiro-Wilk, D’Agostino, Anderson-Darling, Kolmogorov-Smirnov), QQ plot, Grubbs and ROUT outlier tests (implement ROUT from the published Motulsky and Brown paper), one-sample t and Wilcoxon.
- Graphs: dot/scatter plot, bar with error bars, box-and-whisker, violin, XY scatter and line, grouped bars; automatic bar labels (mean, median, n); a style inspector for colors, fonts, axes, point shapes.
- Export: PNG, SVG, PDF with user-set size and DPI; saved export defaults.
- **Acceptance:** golden tests pass for every statistic; editing a cell updates results and graph in under 1 second for tables up to 1,000 rows; exported file matches the screen.

### Phase 2: Group comparisons

- t tests (paired, unpaired, Welch), Mann-Whitney, Wilcoxon, two-sample KS, and many t tests at once with false discovery rate (Benjamini-Hochberg, Benjamini-Krieger-Yekutieli) or Bonferroni, plus a volcano plot.
- One-way ANOVA (ordinary, repeated measures, Brown-Forsythe, Welch), Kruskal-Wallis, Friedman. Multiple comparisons: Tukey, Dunnett, Bonferroni, Holm-Sidak, Fisher LSD, Newman-Keuls, Dunn, Games-Howell, Tamhane T2, Dunnett T3, and post-test for trend, with confidence intervals and adjusted P values.
- Two-way ANOVA (including repeated measures and missing values via a mixed model); three-way later.
- Cross-cutting: an assumptions checklist for every analysis, effect sizes, plain-language result text, an auto-generated methods paragraph, and significance stars and comparison brackets on graphs that update when the analysis changes.
- **Acceptance:** golden tests against R (for example car, emmeans, afex) or SciPy/statsmodels; brackets update live; every analysis shows its checklist.

### Phase 3: Regression and curve fitting

- Simple linear regression and correlation (Pearson, Spearman): slope and intercept CIs, runs test, residual plots, comparing slopes and intercepts, interpolation, Deming regression.
- Nonlinear regression, one click: pick an equation and the app fits, shows the parameter table, draws the curve, and interpolates unknowns. Start with about 20 equations (3- and 4-parameter dose-response, Michaelis-Menten, one- and two-phase decay, exponential growth, logistic, Gompertz, one-site binding, Hill) and grow toward 100+.
- Then add: global fitting with shared parameters, constraints, weighting, robust fitting, outlier identification, model comparison (extra sum-of-squares F test, AICc), parameter comparison between datasets, symmetrical and profile-likelihood CIs, confidence and prediction bands, residual diagnostics, and user-defined equations through the safe evaluator.
- **Acceptance:** fits match R nls or published parameter values within stated tolerance; failed fits produce a plain-language diagnosis, never a stack trace.

### Phase 4: Categorical, survival, and clinical analyses

- Contingency tables: chi-square, Fisher’s exact, relative risk and odds ratio with CIs.
- Survival tables: Kaplan-Meier, log-rank (including trend), Cox proportional hazards; curves with censor marks.
- Parts-of-whole tables with pie and donut graphs; ROC curves; Bland-Altman plots.
- **Acceptance:** cross-checked against lifelines and R survival output.

### Phase 5: Multiple variables, formulas, and multivariate analysis

- Multiple variables table (numeric and text columns, automatic categorical encoding with a chosen reference level).
- Calculated columns: type = to start a spreadsheet-style formula; live updates; dependency graph with cycle detection; built on the safe evaluator.
- Data wrangling: select subsets by column, row range, or condition; reshape into other table types.
- N-way ANOVA, multiple linear, logistic, and Poisson regression with interpolation, PCA (parallel analysis, Kaiser criterion, proportion of variance; scree, loading, and biplots), and bubble plots (position, color, size).
- **Acceptance:** statsmodels and R cross-checks; formulas cannot form cycles; no unsafe evaluation (fuzz-tested).

### Phase 6: Power, nested data, simulation, collaboration, polish

- Sample size and power analysis; nested tables (nested t test, nested one-way ANOVA); simulations and Monte Carlo; area under the curve; transform, normalize, transpose, baseline subtraction, fractions of totals.
- Layouts (multi-graph figures), templates, original tutorial datasets, and in-app plain-language help beside each analysis.
- Sharing: roles, view-only share links.
- **Acceptance:** documented validation for every analysis; e2e tests cover the main workflows for two users at once.
