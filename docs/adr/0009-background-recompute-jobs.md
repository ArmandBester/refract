# ADR 0009: Background bulk recompute jobs and progress polling

- **Status:** Accepted
- **Date:** 2026-12-24

## Context

Bulk stale recompute waits for every stale saved analysis to finish before the HTTP
response returns. A large table with several stale results can make that request slow or
time out. The project stack treats analyses as background jobs with progress updates, but
the reusable process-pool and Server-Sent Events infrastructure is not built yet.

## Decision

- **Job state:** each table has one `saved_analysis_recompute_jobs` row (migration
  `0009_recompute_jobs`) keyed by `table_id`. It stores status (`running`, `completed`,
  or `failed`), stale total, processed/recomputed/failed/changed counts, undo availability,
  finished item summaries, an error message, timestamps, and a `claimed` flag
  (migration `0011_recompute_job_claims`). Table deletion cascades.
- **Start:** `POST /api/tables/{table_id}/saved-analyses/recompute-stale` creates or
  resets the table's job, clears the previous undo batch, and returns `202` with the job
  state. If a job for the table is already running, the request returns that job without
  starting another. The reset uses a conditional update so only one request can claim a
  start, and a new row relies on the unique `table_id` index. If the executor rejects the
  worker submission, the job is marked `failed` with the error message, so it does not
  block later starts or undo. When no stale results exist,
  the job is immediately `completed` with a zero total.
- **Worker:** the API submits the job to a small in-process `ThreadPoolExecutor` owned by
  the app lifespan. The worker opens its own database session and atomically claims the
  job by setting `claimed` before any analysis work, so a second worker for the same
  running job exits without running. It copies the table state when the job starts, and
  recomputes one stale result at a time against that copy. Saved results
  and fingerprints use the copied state, so edits made during the run leave those results
  stale against the current table. Each saved analysis has an integer version that changes
  on rename, pin, single recompute, and undo. The worker records versions when the job
  starts and writes a saved result only if the row still exists with the same version, so a
  concurrent change, rename, delete, or single recompute is never overwritten; that item is
  reported as skipped with a `skip_reason` of `changed` or `deleted` and stays stale, and
  the job stores a `skipped` count (migration `0012_recompute_job_skipped`). The worker
  commits each saved result and job
  progress, and stores each successful undo snapshot with the new version as it goes.
  Unexpected worker errors
  mark the job `failed` and keep committed progress. Shutdown waits for active workers
  before disposing the database engine.
- **Progress:** `GET /api/tables/{table_id}/saved-analyses/recompute-stale` returns the
  current job (404 when none exists). The frontend polls this route every 500 ms while the
  status is `running`, shows processed counts and finished items, and refreshes the saved
  list and details when the job finishes. Reloading the page reconnects to the running
  job.
- **Cancel:** `POST /api/tables/{table_id}/saved-analyses/recompute-stale/cancel` sets a
  `cancel_requested` flag (migration `0013_recompute_job_cancel`) on a running job and
  returns it. The worker checks the flag before each saved analysis, stops after the
  current item, and marks the job `cancelled` with the committed progress. A cancelled
  job keeps its partial undo batch and can be started again. Cancel returns 404 when the
  table has no job and 409 when no job is running. The frontend shows a Cancel button
  while a job is running and disables it while cancellation is pending.
- **Startup recovery:** when the backend starts, any job left in the `running` state is
  marked `failed` with an interrupted message. A restart cannot leave a table stuck with
  polling and undo blocked. Committed progress and undo snapshots stay in place.
- **Undo:** undo returns 409 while a job is running. After the job finishes, undo restores
  the stored batch and marks the job's `undo_available` flag false. Undo restores an item
  only if its version still matches the version written by the bulk job, so a later change
  or single recompute is not overwritten; those entries are counted as `skipped` in the
  undo response. Failed items keep their old snapshots, stay stale, and are left out of the
  undo batch.

## Consequences

- The start request returns before analysis work runs, so large tables do not hold one
  request open.
- Progress survives a page reload and is visible from any request that can read the table.
- This job runner uses a process-local thread pool and HTTP polling. Per-analysis process
  isolation, timeouts, memory limits, and Server-Sent Events remain follow-up work for the
  shared jobs infrastructure; other analyses still run synchronously.
