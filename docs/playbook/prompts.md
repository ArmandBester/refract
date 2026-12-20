## 6. Prompt templates

### 6.1 Kickoff prompt (first session)

```
Read AGENTS.md fully. We are starting Phase 0. Do not write code yet.
1. Propose the repo tree, Dockerfile, compose.yaml, CI workflow, and the auth design for both AUTH_MODE values.
2. List the five riskiest assumptions in the plan and how a small spike could test each.
3. Propose evaluation criteria and a spike plan for choosing the spreadsheet grid (Glide Data Grid vs react-datasheet-grid).
Wait for my approval before implementing.
```

### 6.2 Vertical slice template

```
Slice: <one sentence, e.g. 'Column table with paste-from-Excel entry and Column Statistics'>
Context: read AGENTS.md, docs/PROGRESS.md, and <relevant ADRs>.
Deliver in this order: (1) plan and open questions; (2) API contract (Pydantic models and endpoints); (3) tests; (4) backend implementation; (5) frontend; (6) docs updates.
Acceptance criteria: <bullets>
Out of scope: <bullets>
Done means: ruff, mypy, pytest, frontend build, and the compose smoke test pass, and docs/PROGRESS.md lists what is done, what is next, and known issues.
```

### 6.3 Statistical analysis template

```
Implement analysis: <name, e.g. 'Two-way ANOVA with Tukey multiple comparisons'>.
1. Write docs/stats/<name>.md: formulas, assumptions, references, and the reference implementation we validate against.
2. Create golden datasets using committed R scripts (do not type expected values from memory) and tests with stated tolerances.
3. Implement the params model, compute function, result model, assumptions checklist, and plain-language summary.
4. Handle edge cases (missing values, unequal n, zero variance, ties, tiny n) with clear user-facing messages.
5. Report anywhere our output differs from the reference, and why.
```

### 6.4 Skeptical review prompt (run after every slice)

```
Act as a skeptical reviewer of the last slice. List statistical, security (access control, injection, resource exhaustion), concurrency, and UX risks. Check whether any computation leaked into the frontend, and whether tests assert real numerical values rather than just that code runs. Rank proposed fixes by severity. Do not change anything yet.
```

### 6.5 Drift recovery prompt

```
Stop. Re-read AGENTS.md. Summarize in five bullets what we decided about <topic>, say where your last change departs from it, and propose the smallest fix. If you believe the decision should change, write an ADR instead of changing code.

## Reference docs (read only when relevant)
- Starting a slice: read the current phase in docs/playbook/roadmap.md
- Writing any statistical code: read docs/playbook/validation.md first
- Session state: read docs/PROGRESS.md at the start of every session
```
