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
  `AnalysisExecutor`.
- `AnalysisPool` starts lazy child processes with the Python `spawn` method. Each
  worker runs one task at a time. A worker is replaced when it times out, stops
  unexpectedly, or hits its memory limit.
- Each worker sets a soft address-space limit with `resource.setrlimit(RLIMIT_AS)`
  for the task, then restores the previous soft limit before sending the result.
  The default limit is 1024 MB. A task that raises `MemoryError` returns a clear
  memory-limit failure.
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
  result model. Statistics remain in Python; the frontend does not change.

## Consequences

- Analysis results can be reused across requests and backend restarts until the
  cache entry is evicted.
- A worker crash or timeout cannot take down the web process. The cost is process
  startup time for a new worker.
- Cache rows live in the application database. The cache has a fixed entry limit,
  not a time limit.
- Async analysis job routes and SSE progress come in a later slice. This slice keeps
  the existing synchronous analysis routes and their response shapes.

## Validation

Unit tests cover child-process execution, timeout worker replacement, memory-limit
failure, cache keys, cache hits, cache eviction, and typed errors. API tests cover
worker execution, cache reuse, 504 timeout, and 503 memory failure on SQLite and
Postgres. Migration tests cover table creation and downgrade.
