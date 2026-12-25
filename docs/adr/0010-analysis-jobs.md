# ADR 0010: Analysis process pool, limits, and result cache

## Status

Accepted

## Context

Analyses run in the FastAPI process by default. Long calculations can block request
threads. A calculation with a bug or a very large input can also use too much memory
or time. Repeated requests with the same table snapshot and parameters compute the
same result again and again.

The stack requires analyses to run in a process pool with timeouts and memory limits,
and to cache results by content hash.

## Decision

- All analysis endpoints and saved-analysis recompute paths run through
  `AnalysisExecutor`. Column, Grouped, and Volcano graph endpoints and exports
  run their descriptive, post-hoc, and multiple-t-test analyses through the same
  executor and cache. XY graph regression and nonlinear fitting stay in the graph
  builder.
- `AnalysisPool` starts lazy child processes with the Python `spawn` method. Each
  worker runs one task at a time. A worker is replaced when it times out, stops
  unexpectedly, or hits its memory limit.
- Each worker sets a soft address-space limit with `resource.setrlimit(RLIMIT_AS)`
  for the task, then restores the previous soft limit before sending the result.
  The default limit is 1024 MB. A task that raises `MemoryError`, or a low-memory
  `SystemError` from the C API, returns a clear memory-limit failure.
- The default task timeout is 60 seconds. A timed-out worker is terminated and
  replaced. API routes return 504 on timeout and 503 on memory or worker failure.
  Input errors still return 422.
- `analysis_cache` stores successful result JSON by SHA-256 content hash. The hash
  includes a cache format version, analysis key, resolved parameters, table identity
  and name, and the analysis input fingerprint. Cache hits update `last_used_at`.
  The cache removes the least recently used rows above its entry limit (default 500;
  0 disables storage).
- Settings are explicit: `ANALYSIS_POOL_WORKERS=2`, `ANALYSIS_TIMEOUT_SECONDS=60`,
  `ANALYSIS_MEMORY_LIMIT_MB=1024`, and `ANALYSIS_CACHE_MAX_ENTRIES=500`.
- The worker returns serialized JSON and the parent validates it with the endpoint
  result model. Statistics remain in Python.
- Async jobs use in-memory status records in `AnalysisJobManager`. Jobs are bounded
  by a time to live for finished jobs (`ANALYSIS_JOB_TTL_SECONDS=600`) and a maximum
  count (`ANALYSIS_JOB_MAX_JOBS=500`). The store evicts the oldest finished job when
  full, and rejects a new job with 503 when all stored jobs are still running.
- `POST /api/tables/{table_id}/analysis-jobs` validates ownership, analysis key, and
  parameters, freezes the table snapshot, and returns 202. `GET /api/analysis-jobs/{id}`
  returns status, `GET /api/analysis-jobs/{id}/result` returns the result or the mapped
  error, and `GET /api/analysis-jobs/{id}/events` streams SSE `status` events followed
  by one `result` or `error` event. Jobs are owner-scoped and disappear on restart.
- Job worker threads match `ANALYSIS_POOL_WORKERS`. A client disconnect does not
  cancel a running job; cancellation is deferred.
- Frontend analysis helpers use one shared job helper with `EventSource`. The helper
  keeps the existing `compute*` signatures and falls back to status polling after a
  stream connection error.

## Consequences

- Analysis results can be reused across requests and backend restarts until the
  cache entry is evicted.
- A worker crash or timeout cannot take down the web process. The cost is process
  startup time for a new worker.
- Cache rows live in the application database. The cache has a fixed entry limit,
  not a time limit.
- Job status lives in memory only, so a backend restart loses running and finished
  jobs. The existing synchronous analysis routes stay available.
- Each job freezes the table snapshot at creation, so later edits do not change a
  job that is queued or running.

## Validation

Unit tests cover child-process execution, timeout worker replacement, memory-limit
failure, cache keys, cache hits, cache eviction, typed errors, job status changes,
error mapping, ownership, snapshot freezing, expiry, capacity limits, and update
signals. API tests cover worker execution, cache reuse, 504 timeout, 503 memory
failure, async job creation, SSE events, result fetch, validation errors, timeout,
memory failure, and owner scoping on SQLite and Postgres. Graph API tests cover
worker execution, cache reuse, per-group grouped descriptive calls, post-hoc
sources, graph exports, 504 timeout, and 503 memory failure. Migration tests cover
table creation and downgrade. Frontend lint and build cover the shared job helper.
