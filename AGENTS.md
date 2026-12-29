# Project: Refract
Open-source, browser-based tool for scientific data analysis and publication-quality graphing, inspired by the Prism workflow: structured data tables -> analyses with plain-language results -> graphs that update live.

## Non-negotiables
- Open source under AGPL-3.0. Every dependency must be license-compatible; record each in docs/licenses.md.
- Docker-first: `docker compose up` yields a working app at http://localhost:8080 with zero other setup.
- Multi-user: each person uses their own browser session; works on localhost and remotely behind HTTPS.
- Python 3.12 for the backend and ALL scientific logic. The frontend is a thin TypeScript layer that renders what the backend describes; it never computes statistics.
- Correctness over features. Every statistical result must match a reference (R, SciPy, statsmodels, or a published textbook example) via golden tests before the feature counts as done.

## Stack (decided; changing it requires an ADR in docs/adr/)
Backend: FastAPI, Pydantic v2, SQLAlchemy 2 + Alembic, Postgres (SQLite in single-user mode), uv, pytest, ruff, mypy.
Science: NumPy, pandas, SciPy, statsmodels, lifelines, scikit-learn, lmfit, scikit-posthocs. Check the license before adding anything (pingouin is GPL-3.0).
Graphs: Plotly figures are BUILT IN PYTHON from a Graph Spec (JSON) and rendered in the browser by Plotly.js. Exports use the same figure via Kaleido, so on-screen and exported graphs match.
Frontend: React + TypeScript + Vite, TanStack Query, a spreadsheet-style grid (chosen after the Phase 0 spike), Plotly.js.
Jobs: analyses run in a process pool with timeouts and memory limits; progress is pushed via Server-Sent Events.

## Domain model
Project -> Data tables (8 kinds) -> Analyses -> Results -> Graphs -> Layouts.
- Analyses are pure functions: (table snapshot, parameters) -> Result JSON. Cache by content hash.
- Graphs are pure functions: (table, results, style spec) -> Plotly figure JSON.
- Changing data or parameters invalidates dependents, which recompute in the background and push updates to the browser.
- Projects can store up to 50 named saved custom equations (unique names per project, case-insensitive). Entries keep only the safe expression and parameter names. Forms copy them; analyses and graph settings keep their own copies.
- Calculated columns are optional `formula` fields on Multiple variables table columns. Formulas use same-row `[Column title]` references through the safe AST evaluator, reject cycles and broken references, and store computed text values in rows. See `docs/formulas/calculated-columns.md`.
- Table subsets create a new table in the same project from explicit columns, row selection, and AND conditions through `POST /api/tables/{table_id}/subset`; the source table is unchanged. See `docs/tables/table-subsets.md`.
- Table reshape creates a new table in the same project with a chosen table kind through `POST /api/tables/{table_id}/reshape`, using an explicit mapping of each source column to a target title, role, and group; the kind may stay the same, rows are copied as they are, and the source table is unchanged. See `docs/tables/table-reshape.md`.
- Value reshape changes the values layout through `POST /api/tables/{table_id}/wide-to-long` (stacks chosen value columns into a Multiple variables table) and `POST /api/tables/{table_id}/long-to-wide` (turns name values into Grouped table columns); the source table is unchanged and formulas are not kept. See `docs/tables/table-value-reshape.md`.
- Principal component analysis runs on Multiple variables tables through `POST /api/tables/{table_id}/analyses/pca` with correlation PCA, Kaiser and Horn parallel-analysis retention, and scree, loading, and distance-biplot figures; parallel analysis is limited to 50,000,000 row-column-replicate cells. See `docs/stats/pca.md`.
- Poisson regression runs on Multiple variables tables through `POST /api/tables/{table_id}/analyses/poisson-regression` with a non-negative count outcome, numeric or categorical predictors, explicit categorical reference levels, incidence rate ratios, and overdispersion reported as a warning. See `docs/stats/poisson-regression.md`.
- N-way ANOVA runs on Multiple variables tables through `POST /api/tables/{table_id}/analyses/n-way-anova` with one response column, 2 to 5 ordered factor columns, all interactions, Type I sequential sums of squares, and partial eta squared. Model-adjusted means with proportional weights and plain confidence intervals are available through `POST /api/tables/{table_id}/analyses/n-way-anova-means`. Pairwise and simple-effect comparisons with Holm adjustment within each by group and plain confidence intervals are available through `POST /api/tables/{table_id}/analyses/n-way-anova-comparisons`. Adjusted-mean graphs with plain confidence intervals and optional Holm comparison brackets (all pairs across the plotted margin, or simple effects within chosen by-group factors of the margin) are available through `POST /api/tables/{table_id}/graphs/n-way-anova-means` with export and saved settings. See `docs/stats/n-way-anova.md`, `docs/stats/n-way-anova-means.md`, `docs/stats/n-way-anova-comparisons.md`, and `docs/graphs/n-way-anova-means.md`.
- Bubble plots on Multiple variables tables are available through `POST /api/tables/{table_id}/graphs/bubble` with export and saved settings. X and Y columns set position, an optional size column scales bubble diameter by square root, and an optional color column uses a continuous or categorical scale. See `docs/graphs/bubble.md`.

## Conventions
- Layout: backend/app/{api,core,db,models,services,stats,fitting,graphs,io,jobs}, backend/tests/{unit,golden,api}, frontend/, docker/, docs/{adr,stats}.
- Each analysis lives in backend/app/stats/<name>.py with: a Pydantic params model, a pure compute function, a result model, an assumptions checklist, and a plain-language summary generator.
- Each analysis has docs/stats/<name>.md: formulas, references, the reference implementation compared against, and known differences.
- Type hints everywhere; mypy strict on backend/app/stats and backend/app/fitting.
- Never use eval/exec on user input. User-defined equations and table formulas go through the AST whitelist evaluator in backend/app/fitting/safe_expr.py.
- No hidden defaults: every analysis option is an explicit parameter and is echoed in the results (reproducibility and methods text).
- Keep files under about 500 lines; one analysis per module.

## Working agreement for the AI agent
1. Before any non-trivial slice, write a short plan (files to touch, tests to add, open questions) and wait for approval.
2. For statistical code, write the golden/unit tests first, then implement.
3. Never invent a statistical method or formula. If unsure, say so and name what you would verify.
4. One vertical slice per session. Commit after tests, ruff, and mypy pass.
5. Update AGENTS.md, docs/adr, docs/stats, and docs/PROGRESS.md when decisions or behavior change.
6. Do not copy text, icons, screenshots, datasets, or branding from GraphPad Prism.

