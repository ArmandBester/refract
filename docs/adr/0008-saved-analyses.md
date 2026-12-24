# ADR 0008: Saved analyses and pinned result cards

- **Status:** Accepted
- **Date:** 2026-12-24

## Context

Analysis endpoints are on-demand and recompute from the current table snapshot. Results live
only in the inline panels on a table page, so users cannot keep, pin, rename, or reopen a result
later. The domain model already lists `Project -> Data tables -> Analyses -> Results`, and
analysis functions are pure `(table snapshot, parameters) -> result JSON` functions. The first
step toward persistent analyses is to store explicit options and a result snapshot without
changing the compute layer or adding background jobs.

## Decision

- **Storage:** a new `saved_analyses` table (migration `0006_saved_analyses`) with:
  - `id`;
  - `table_id` (foreign key to `tables.id`, cascade delete, indexed);
  - `analysis_key` (the existing analysis route key);
  - `title` (user-visible title, 1 to 200 characters);
  - `params` (resolved analysis options as JSON);
  - `result` (full result snapshot as JSON, deferred from list queries);
  - `summary` (plain-language result text copied from the snapshot);
  - `table_fingerprint` (SHA-256 of table kind, columns, and rows at save time);
  - `pinned`, `pinned_at`, `created_at`, `updated_at`.
- **Ownership and limits:** ownership is inherited through `table_id -> project_id -> owner_id`.
  Each table may have at most 50 saved analyses. Table renames do not mark results stale; data
  or column changes do. Last write wins, like tables.
- **Freshness:** a saved result is `stale` when its stored input fingerprint differs from the
  current table inputs. The fingerprint includes the table kind, all column headers, and the
  cells the analysis reads. A two-group comparison reads only the rows of its selected groups,
  so edits to unrelated columns do not mark it stale; all other analyses read every row. A
  data migration (`0008_input_fingerprints`) backfills existing saved rows. Stale results keep
  their old snapshot and summary until the user explicitly recomputes them. A failed recompute
  returns 422 and keeps the old snapshot.
- **Server-side compute:** a registry in `app/services/analysis_registry.py` maps every analysis
  key to its label, params model, and existing service runner. Save requests send only the key
  and params; the server validates the params, recomputes from the current table, and stores
  the result. Client-provided result data is never accepted.
- **API:** all routes use existing authentication and owner checks:
  - `GET /api/tables/{table_id}/saved-analyses` returns summaries (no `result` or `params`),
    pinned first by `pinned_at` descending, then newest update.
  - `POST /api/tables/{table_id}/saved-analyses` creates a saved analysis and returns 201 with
    its summary. Body: `{analysis_key, title?, params, pinned}`; omitted title defaults to the
    analysis label.
  - `GET /api/saved-analyses/{id}` returns the summary plus `params` and `result`.
  - `PATCH /api/saved-analyses/{id}` updates `title` or `pinned` and returns the summary.
  - `POST /api/saved-analyses/{id}/recompute` recomputes with stored params on the current
    table and returns the summary.
  - `POST /api/tables/{table_id}/saved-analyses/recompute-stale` starts a background job
    that recomputes every stale saved analysis for the table and returns 202 with counts and
    finished items. Each item reports status, stale flag, changed flag, changed top-level
    result sections, previous and new summary, and the error message for failures. A failed
    item keeps its old snapshot and stays stale; other items still recompute. The job state
    also reports `processed`, `status`, and `undo_available`. `GET` on the same path returns
    the current job for progress polling. See ADR 0009.
  - `POST /api/tables/{table_id}/saved-analyses/recompute-stale/undo` restores the previous
    result, summary, and table fingerprint from the last bulk recompute. A table has at most
    one stored undo batch, in the new `saved_analysis_recompute_batches` table (migration
    `0007_saved_recompute_batches`), with one entry per recomputed item. A bulk call replaces
    the batch; a call that recomputes nothing removes it. After undo, the batch is removed and
    the response reports how many results were restored. A missing batch returns 404, and a
    running bulk job returns 409.
  - `DELETE /api/saved-analyses/{id}` returns 204.
  - Missing or unowned tables/records return 404; invalid keys, params, analysis input, blank
    titles, or the record limit return 422.
- **Frontend:** a shared save control adds a "Pin to table page" checkbox and saves the echoed
  result params from a panel. Saved and pinned cards appear between the table editor and the
  live analysis panels. Cards are collapsed by default and show title, analysis label, summary,
  update time, stale badge, and actions. Expanding loads the detail record and renders the
  existing result view through a frontend key registry. Unsupported keys show a safe fallback
  message instead of crashing. Table saves refresh the list so stale badges update; results are
  not auto-recomputed.
- **Panel coverage:** save controls are wired into every analysis panel. Every backend
  analysis key has a registered full result view, including one-sample and ROUT results.
- **Bulk stale recompute:** when a table has stale cards, the saved section shows a button
  to start the background job for all stale cards. It polls the job for progress, refreshes
  the list and expanded details when the job finishes, and shows a summary: how many results
  were recomputed, failed, or changed, which result sections changed, and the previous and new
  summary text for each changed card.
- **One-click undo:** when the bulk response offers undo, the summary shows an “Undo
  recompute” button. One click restores the previous snapshots, refreshes the cards so stale
  badges return, and reports how many results were restored. A failed bulk item was not
  changed, so it is not part of the undo batch.

## Consequences

- Users can keep and pin result snapshots without changing any statistical computation or
  adding golden fixtures.
- Saved snapshots add storage proportional to result JSON; list queries avoid loading the large
  `result` column. Bulk recompute runs as an explicit background job; there is no automatic
  background invalidation or separate result cache yet.
- The table fingerprint helper can later support content-hash caching and background
  recomputation.
