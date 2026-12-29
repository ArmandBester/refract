# Refract

Open-source, browser-based tool for scientific data analysis and publication-quality
graphing: structured data tables → analyses with plain-language results → graphs that
update live. Licensed under [AGPL-3.0](LICENSE).

This repository is in **Phase 3**: the Phase 0 foundations (both auth modes, project
CRUD, Docker, CI) plus Column/XY/Grouped data tables with a spreadsheet-style grid,
paste-from-Excel, CSV/TSV import, server-computed descriptive statistics, one-sample
t/Wilcoxon tests, ROUT outlier detection, two-group comparisons (Student/Welch/paired t,
Mann-Whitney U, paired Wilcoxon signed-rank, two-sample Kolmogorov-Smirnov), and
multiple t tests with Benjamini-Hochberg, Benjamini-Krieger-Yekutieli, or Bonferroni
adjustment, ordinary or Welch one-way ANOVA, Tukey HSD, Games-Howell, Tamhane T2,
Dunnett, and Dunn post-hoc comparisons, Kruskal-Wallis, Friedman, Nemenyi, one-way
repeated-measures ANOVA, two-way ANOVA, N-way ANOVA, adjusted means on Multiple
variables tables, repeated-measures two-way ANOVA (mixed
design), repeated-measures simple-effects post-hoc tests, and repeated-measures
post-hoc pairwise tests on Grouped tables, simple linear, Deming, and multiple linear
regression, nonlinear curve fitting (fixed values, bounds, shared-parameter global
fits, weighting, interpolation, model comparison, confidence bands, and residual
plots), saved analyses with pinned result cards, and async analysis jobs with SSE
progress, plus backend-built Plotly graphs for Column
(dot, bar with error bars, box-and-whisker, violin, QQ, frequency histogram), XY
(scatter, line, nonlinear), Grouped (bar), and Volcano tables with a style inspector,
N-way ANOVA adjusted-mean graphs with optional all-pairs or simple-effect comparison brackets on Multiple
variables tables, per-table persisted graph settings, and PNG/SVG/PDF export with
saved defaults.
Further analyses and polish arrive next — see `docs/playbook/roadmap.md` and
`docs/PROGRESS.md`.

## Quick start (Docker)

```bash
docker compose up --build
```

Then open <http://localhost:8080>. By default the app runs in `single_user` mode: it
uses SQLite in a Docker volume, has no login screen, and binds to `127.0.0.1` only
(intended for local use). Create a project and reopen it to verify the install.

### Multi-user mode behind HTTPS

Copy `.env.example` to `.env` and set at least:

```dotenv
AUTH_MODE=multi_user
DATABASE_URL=postgresql+psycopg://refract:refract@postgres:5432/refract
REFRACT_BIND=0.0.0.0
COOKIE_SECURE=1
```

`COOKIE_SECURE=1` requires HTTPS (terminate TLS at a reverse proxy in front of the app).
Use strong Postgres credentials and a non-default `POSTGRES_PASSWORD` outside local
testing.

## Local development

Backend (Python 3.12+ and [uv](https://docs.astral.sh/uv/)):

```bash
cd backend
uv sync
DATABASE_URL=sqlite:///./refract.db AUTH_MODE=single_user uv run alembic upgrade head
uv run uvicorn app.main:app --reload --port 8000
```

Frontend (Node 20+ and pnpm 9; Vite proxies `/api` to port 8000):

```bash
cd frontend
pnpm install
pnpm dev
```

Checks:

```bash
cd backend && uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest
cd frontend && pnpm lint && pnpm build
```

Golden reference checks (requires R 4.6.2 and these R packages: `mcr`, `multcomp`,
`dunn.test`, `emmeans`, `pROC`, `survival`, and `nlme`; `survival` and `nlme` are
recommended packages that normally come with R):

```bash
Rscript -e 'install.packages(c("mcr", "multcomp", "dunn.test", "emmeans", "pROC", "survival", "nlme"), repos = "https://cloud.r-project.org")'
(cd backend && uv run ruff check tests/golden && uv run ruff format --check tests/golden && uv run mypy --strict --explicit-package-bases tests/golden)
./scripts/check_golden.sh
```

This runs both golden guard scripts first, then runs every
`backend/tests/golden/**/generate.R`, fails if any golden file changes, and runs
the golden tests. CI runs the same checks in its `golden` job.

The non-base R packages are used by these generators: `mcr` (Deming regression),
`multcomp` (Dunnett), `dunn.test` (Dunn post-hoc), `emmeans` (repeated-measures
simple effects), `pROC` (ROC), `survival` (survival and Cox), and `nlme`
(repeated-measures mixed model). Other generators use base R.

The analyses, saved-analysis, project, table, auth, graph-settings, graph, graph-export, health,
analysis-export, acceptance, migration, and SPA API test modules also run
against Postgres when `REFRACT_TEST_DATABASE_URL` points to a test database, for example
`postgresql+psycopg://refract:refract@127.0.0.1:5432/refract_test`.
The URL must use PostgreSQL and the database name must end in `_test`.
Postgres cases are skipped when the variable is not set. Set
`REFRACT_REQUIRE_POSTGRES_TESTS=1` to fail when the URL is missing or any Postgres test is
skipped; CI sets this flag.

Graph export tests and local exports require Chrome or Chromium on the machine; the
Docker image includes it. See `docs/graphs/export.md`.

Analyses run in a small process pool with a hard timeout and per-worker memory
limit. Successful results are cached by content hash. Analysis panels submit async
jobs and receive progress and results over Server-Sent Events. Defaults are
`ANALYSIS_POOL_WORKERS=2`, `ANALYSIS_TIMEOUT_SECONDS=60`,
`ANALYSIS_MEMORY_LIMIT_MB=1024`, `ANALYSIS_CACHE_MAX_ENTRIES=500`,
`ANALYSIS_JOB_TTL_SECONDS=600`, and `ANALYSIS_JOB_MAX_JOBS=500`; see
`docs/adr/0010-analysis-jobs.md`.

## Project layout

- `backend/app/` — FastAPI app (`api`, `core`, `db`, `models`, `services`, `stats`,
  `graphs`, `io`, `jobs`; `fitting` is reserved for later phases).
- `backend/migrations/` — Alembic migrations.
- `backend/tests/` — `unit`, `api`, and `golden` tests (with committed R generators).
- `frontend/` — React + TypeScript + Vite + TanStack Query + React Router.
- `docker/` — container entrypoint. `Dockerfile` and `compose.yaml` are at the root.
- `docs/` — `adr/`, `stats/`, `graphs/`, `playbook/`, `licenses.md`, `PROGRESS.md`.
- `.github/workflows/ci.yml` — backend, frontend, and compose smoke test jobs.

## Documentation

- [AGENTS.md](AGENTS.md) — project rules, stack, and working agreement.
- [docs/PROGRESS.md](docs/PROGRESS.md) — what is done, what is next, known issues.
- [docs/adr/0001-auth-sessions-and-modes.md](docs/adr/0001-auth-sessions-and-modes.md) —
  auth session and mode design.
- [docs/adr/0002-spreadsheet-grid.md](docs/adr/0002-spreadsheet-grid.md) —
  spreadsheet grid selection and spike results.
- [docs/adr/0003-table-model.md](docs/adr/0003-table-model.md) — table storage model,
  API, and CSV import rules.
- [docs/adr/0004-analysis-api.md](docs/adr/0004-analysis-api.md) — on-demand analysis
  endpoint convention.
- [docs/adr/0005-graph-specs.md](docs/adr/0005-graph-specs.md) — graph specs and
  backend-built Plotly figures.
- [docs/adr/0006-graph-exports.md](docs/adr/0006-graph-exports.md) — Kaleido static
  exports, Chromium runtime, and per-table export defaults.
- [docs/adr/0007-graph-settings.md](docs/adr/0007-graph-settings.md) — persisted
  per-table graph core/style settings.
- [docs/adr/0008-saved-analyses.md](docs/adr/0008-saved-analyses.md) — saved analysis
  snapshots, staleness fingerprints, and pinned result cards.
- [docs/adr/0010-analysis-jobs.md](docs/adr/0010-analysis-jobs.md) — analysis process
  pool, limits, and content-hash result cache.
- [docs/stats/descriptive.md](docs/stats/descriptive.md) — descriptive statistics
  formulas, references, and validation.
- [docs/stats/two-group.md](docs/stats/two-group.md) — two-group test parameters,
  formulas, references, R validation, and known differences.
- [docs/stats/multiple-t-tests.md](docs/stats/multiple-t-tests.md) — multiple t tests,
  p-value adjustments, formulas, R validation, and conventions.
- [docs/stats/one-way-anova.md](docs/stats/one-way-anova.md) — ordinary and Welch
  one-way ANOVA, effect sizes, Bartlett's test, formulas, and R validation.
- [docs/stats/kruskal-wallis.md](docs/stats/kruskal-wallis.md) — rank-based
  Kruskal-Wallis, tie correction, rank epsilon squared, formulas, and R validation.
- [docs/stats/friedman.md](docs/stats/friedman.md) — Friedman repeated-measures test,
  tie correction, Kendall's W, block and treatment summaries, formulas, and R validation.
- [docs/stats/nemenyi.md](docs/stats/nemenyi.md) — Nemenyi all-pairs post-hoc
  comparisons after Friedman, q statistics, studentized range p-values, formulas,
  and R validation.
- [docs/stats/two-way-anova.md](docs/stats/two-way-anova.md) — two-way ANOVA for
  Grouped tables, Type I sums of squares, effect sizes, formulas, and R validation.
- [docs/stats/n-way-anova.md](docs/stats/n-way-anova.md) — N-way ANOVA for Multiple
  variables tables, 2 to 5 ordered factors, all interactions, and R validation.
- [docs/stats/n-way-anova-means.md](docs/stats/n-way-anova-means.md) — model-adjusted
  means after N-way ANOVA with proportional weights, plain confidence intervals, and
  R `emmeans` validation.
- [docs/stats/n-way-anova-comparisons.md](docs/stats/n-way-anova-comparisons.md) —
  pairwise and simple-effect comparisons after N-way ANOVA with Holm adjustment within
  each by group, plain confidence intervals, and R `emmeans` validation.
- [docs/stats/repeated-measures-anova.md](docs/stats/repeated-measures-anova.md) —
  one-way repeated-measures ANOVA for Grouped tables, Mauchly, Greenhouse-Geisser,
  and Huynh-Feldt sphericity diagnostics, formulas, and R validation.
- [docs/stats/repeated-measures-two-way-anova.md](docs/stats/repeated-measures-two-way-anova.md) —
  mixed-design repeated-measures two-way ANOVA (between-subjects Factor A,
  within-subjects Factor B), sphericity diagnostics, formulas, and R validation.
- [docs/stats/repeated-measures-simple-effects.md](docs/stats/repeated-measures-simple-effects.md) —
  repeated-measures simple-effects post-hoc tests (simple main effects and
  pairwise comparisons), separate or pooled mixed-ANOVA error terms, adjustment
  families, formulas, and R/emmeans validation.
- [docs/stats/repeated-measures-posthoc.md](docs/stats/repeated-measures-posthoc.md) —
  repeated-measures pairwise post-hoc t tests, p-value adjustments, confidence
  intervals, Cohen's d, formulas, and R validation.
- [docs/stats/repeated-measures-mixed-model.md](docs/stats/repeated-measures-mixed-model.md) —
  random-intercept mixed model for missing repeated measures, likelihood-ratio
  test, variance components, and R validation.
- [docs/stats/dunn.md](docs/stats/dunn.md) — Dunn post-hoc comparisons, p-value
  adjustments, formulas, and R validation.
- [docs/stats/tukey-hsd.md](docs/stats/tukey-hsd.md) — Tukey HSD post-hoc
  comparisons after one-way ANOVA, simultaneous intervals, formulas, and R
  validation.
- [docs/stats/games-howell.md](docs/stats/games-howell.md) — Games-Howell
  post-hoc comparisons for unequal sample sizes and variances, simultaneous
  intervals, formulas, and R validation.
- [docs/stats/tamhane-t2.md](docs/stats/tamhane-t2.md) — Tamhane T2 post-hoc
  comparisons for unequal variances, Dunn-Sidak adjusted p-values, pairwise
  intervals, formulas, and R validation.
- [docs/stats/dunnett.md](docs/stats/dunnett.md) — Dunnett post-hoc
  comparisons against a control group, simultaneous intervals, formulas, and R
  validation.
- [docs/stats/nonlinear-model-comparison.md](docs/stats/nonlinear-model-comparison.md) —
  nonlinear model comparison per Y column, AICc, nested extra sum-of-squares F
  tests, weighting, and R validation.
- [docs/stats/global-nonlinear-model-comparison.md](docs/stats/global-nonlinear-model-comparison.md) —
  global nonlinear model comparison with shared parameters across Y columns,
  AICc, nested extra sum-of-squares F tests, weighting, and R validation.
- [docs/stats/deming-regression.md](docs/stats/deming-regression.md) — Deming regression,
  jackknife confidence intervals, formulas, and R `mcr` validation.
- [docs/stats/compare-slopes-intercepts.md](docs/stats/compare-slopes-intercepts.md) —
  compare slopes and intercepts of two lines, F tests, formulas, and R validation.
- [docs/graphs/column.md](docs/graphs/column.md) — Column graph types, options, and
  validation.
- [docs/graphs/xy.md](docs/graphs/xy.md) — XY scatter/line graphs, row ordering, and
  validation.
- [docs/graphs/bland-altman.md](docs/graphs/bland-altman.md) — Bland-Altman graph,
  options, lines, and settings.
- [docs/stats/bland-altman.md](docs/stats/bland-altman.md) — Bland-Altman agreement
  analysis, limits of agreement, formulas, and R validation.
- [docs/graphs/grouped.md](docs/graphs/grouped.md) — Grouped bar graphs, replicate
  grouping, and validation.
- [docs/graphs/volcano.md](docs/graphs/volcano.md) — Volcano plots from multiple t
  tests, options, thresholds, and validation.
- [docs/graphs/n-way-anova-means.md](docs/graphs/n-way-anova-means.md) — N-way ANOVA
  adjusted-mean graphs, confidence intervals, optional comparison brackets, and export.
- [docs/graphs/export.md](docs/graphs/export.md) — PNG/SVG/PDF export options, routes,
  saved defaults, and runtime requirements.
- [docs/licenses.md](docs/licenses.md) — dependency license inventory.
- [docs/playbook/](docs/playbook/) — roadmap, prompt templates, statistical validation
  protocol.
