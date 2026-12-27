# ADR 0003: Table storage model and API

- **Status:** Accepted
- **Date:** 2026-12-20 (updated 2026-12-27 for the Multiple variables table kind, calculated columns, table subsets, table reshape, and table value reshape)

## Context

Phase 1 starts with data tables as the source of truth for all downstream analyses and
graphs. The first slice needs Column, XY, and Grouped tables, cell entry from a
spreadsheet-style grid, replicate sub-columns, and CSV/TSV import, with per-user
ownership inherited from projects. The full eight-kind model arrives over later phases,
so the schema should stay simple while leaving room for new kinds and roles.

## Decision

- **Database shape:** a `tables` row belongs to a project (`project_id`, `ON DELETE
  CASCADE`) and stores:
  - `kind`: `column`, `xy`, `grouped`, `contingency`, `survival`, `parts_of_whole`, or
    `multiple_variables`;
  - `columns`: ordered JSON list of `{title, role, group}`;
  - `rows`: rectangular JSON matrix of string cells or `null`, width equal to
    `len(columns)`;
  - timestamps. Table order is by id.
- **Kinds and roles:**
  - `column` and `grouped`: all columns have role `value`.
  - `xy`: columns have role `x` or `y`, with at least one of each.
  - `parts_of_whole`: a `label` column first and one `value` column.
  - `contingency`, `survival`, `roc`, and `bland-altman` use their own roles as
    documented in their analysis and graph docs.
  - `multiple_variables` (Phase 5): all columns have role `value`, with three default
    columns (`Column 1` to `Column 3`) and 10 rows. Cells hold any text, so a column
    can contain numbers, labels, or a mix. The table does not force a column type in
    this slice; later analyses will choose variable columns and categorical reference
    levels. Migration `0018_widen_table_kind` grows `tables.kind` from 16 to 32
    characters so `multiple_variables` fits.
  - `group` is an optional free-text replicate/group header label (rendered as grouped
    column headers in Glide Data Grid).
  - `formula` is an optional field on Multiple variables `value` columns. It holds a
    same-row expression that references columns as `[Title]`, uses the safe AST
    evaluator, and is recomputed on the server after every table change. Calculated
    cells are stored in `rows` as text and are read-only through batch cell updates.
    Cycles, unknown or ambiguous references, and formulas on other table kinds return
    HTTP 422. See `docs/formulas/calculated-columns.md`. Formulas are stored in the
    existing `columns` JSON, so no migration is needed.
- **API (all owner-scoped through the parent project):**
  - `GET /api/projects/{project_id}/tables` — summaries with dimensions.
  - `POST /api/projects/{project_id}/tables` — create with kind-specific defaults
    (2 columns × 10 rows unless `row_count`/`columns` are supplied).
  - `POST /api/projects/{project_id}/tables/import` — JSON payload containing delimited
    text, name, kind, optional header flag and delimiter; parsed on the server.
  - `GET|PATCH|DELETE /api/tables/{table_id}` — fetch, structural update/rename, delete.
  - `PATCH /api/tables/{table_id}/cells` — batch sparse cell updates; rejects any
    out-of-bounds cell atomically with 422.
  - `POST /api/tables/{table_id}/subset` — create a new table in the same project
    from explicit column indices, row selection (`all`, zero-based half-open `range`,
    or unique `indices`), and AND conditions. Conditions use structured operators and
    text values. Selected columns are validated for the table kind; calculated columns
    keep their formula only when all referenced columns are selected. See
    `docs/tables/table-subsets.md`.
  - `POST /api/tables/{table_id}/reshape` — create a new table in the same project
    with a chosen table kind, which may be the same as the source kind. An explicit
    mapping gives each source column exactly once with its target title, role, and
    group; rows are copied as they are. Target kind column and cell rules are
    validated, and calculated columns keep formulas only for `multiple_variables`
    target tables. See `docs/tables/table-reshape.md`.
  - `POST /api/tables/{table_id}/wide-to-long` — create a Multiple variables table by
    stacking chosen value columns into one value column with an explicit label
    column; key columns are copied as value columns. `POST
    /api/tables/{table_id}/long-to-wide` — create a Grouped table where unique name
    values become columns (title and group equal to the name) and unique key tuples
    become rows. Duplicate key and name pairs return 422; formulas are not kept;
    results are limited to 10,000 rows and 500 columns. See
    `docs/tables/table-value-reshape.md`.
- **CSV/TSV import:** pure parser in `app/io/csv_import.py`: trims cells, maps empty
  cells to `null`, drops empty/trailing rows, pads short rows, auto-detects tab,
  semicolon, or comma when asked, BOM-tolerant. Limits: 10,000 rows, 500 columns,
  5,000 characters per cell, 5 MB request text. Headers default to `Column N`; XY
  import assigns the first column to `x` and remaining columns to `y`.
- **Immutability/update semantics:** serverside updates assign new lists so SQLAlchemy
  detects JSON changes. Structural `PATCH` with columns pads/truncates rows to the new
  width; any `rows` payload must match the resulting width. No optimistic concurrency
  token yet: concurrent edits to the same table are last-write-wins per request.
- **Client:** Glide Data Grid renders the grid. The frontend keeps a local table copy,
  batches cell edits into `PATCH /cells`, queues mutations in order, and maintains a
  bounded (50-entry) undo/redo history of cell and structural actions. Pasting a range
  larger than the table auto-expands rows/columns locally and saves the new structure.

## Consequences

- JSON storage is simple and portable between SQLite and Postgres for Phase 1 table
  sizes; very wide/long tables or partial cell updates at scale may motivate normalized
  cell storage later (a new ADR would be required).
- Every analysis can consume the same `(kind, columns, rows)` snapshot, and content
  hashing/caching can be added without changing the wire format.
- Last-write-wins on simultaneous structural patches is tracked as a known limitation;
  collaborative editing is out of scope for Phase 1.
- Import limits are explicit and tested; raising them requires benchmarks and resource
  controls in the jobs layer.
