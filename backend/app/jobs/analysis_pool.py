"""Process pool for running statistical analyses with hard limits."""

from __future__ import annotations

import json
import multiprocessing
import os
import queue
import threading
from dataclasses import dataclass
from multiprocessing.connection import Connection
from multiprocessing.process import BaseProcess
from typing import Any


class AnalysisError(Exception):
    """Base class for analysis execution failures."""


class AnalysisTimeoutError(AnalysisError):
    """Raised when an analysis or worker wait exceeds its time limit."""


class AnalysisWorkerError(AnalysisError):
    """Raised when an analysis worker cannot complete the task."""


class AnalysisPoolClosedError(AnalysisWorkerError):
    """Raised when work is sent to a closed analysis pool."""


@dataclass
class _Worker:
    process: BaseProcess
    connection: Connection


def _preload_analysis_runtime() -> None:
    from app.services import analysis_registry  # noqa: F401


def _worker_error(kind: str, message: str) -> dict[str, Any]:
    return {"ok": False, "kind": kind, "message": message}


def _is_low_memory_system_error(exc: SystemError) -> bool:
    message = str(exc).lower()
    return (
        "without setting an exception" in message
        or "without exception set" in message
        or "cannot allocate memory" in message
        or "out of memory" in message
    )


def _set_memory_limit(memory_limit_mb: int) -> tuple[int, int]:
    import resource

    soft, hard = resource.getrlimit(resource.RLIMIT_AS)
    limit = memory_limit_mb * 1024 * 1024
    if hard != resource.RLIM_INFINITY:
        limit = min(limit, hard)
    resource.setrlimit(resource.RLIMIT_AS, (limit, hard))
    return soft, hard


def _restore_memory_limit(previous: tuple[int, int]) -> None:
    import resource

    try:
        resource.setrlimit(resource.RLIMIT_AS, previous)
    except (OSError, ValueError):
        pass


def _run_registered_analysis(task: dict[str, Any]) -> dict[str, Any]:
    from pydantic import ValidationError

    from app.models import DataTable
    from app.services.analysis_registry import ANALYSIS_SPECS

    analysis_key = str(task["analysis_key"])
    spec = ANALYSIS_SPECS.get(analysis_key)
    if spec is None:
        raise ValueError(f"Unknown analysis key: {analysis_key}")
    table_payload = task["table"]
    table = DataTable(
        id=int(table_payload["id"]),
        name=str(table_payload["name"]),
        kind=str(table_payload["kind"]),
        entry_mode=str(table_payload.get("entry_mode") or "raw"),
        summary_sd_kind=table_payload.get("summary_sd_kind"),
        columns=table_payload["columns"],
        rows=table_payload["rows"],
    )
    try:
        resolved = spec.params_model.model_validate(task["params"])
    except ValidationError as exc:
        first = exc.errors()[0]["msg"] if exc.errors() else str(exc)
        raise ValueError(f"Invalid analysis parameters: {first}") from exc
    result = spec.run(table, resolved)
    result_payload = result.model_dump(mode="json")
    json.dumps(result_payload, allow_nan=False)
    summary = getattr(result, "summary", "")
    return {
        "ok": True,
        "params": resolved.model_dump(mode="json"),
        "result": result_payload,
        "summary": summary if isinstance(summary, str) else "",
        "worker_pid": os.getpid(),
    }


def _execute_worker_task(task: dict[str, Any], memory_limit_mb: int) -> dict[str, Any]:
    try:
        previous = _set_memory_limit(memory_limit_mb)
    except (OSError, ValueError) as exc:
        return _worker_error("error", f"Could not set the analysis memory limit: {exc}")
    response: dict[str, Any] | None = None
    error_kind: str | None = None
    error_message = ""
    try:
        response = _run_registered_analysis(task)
    except MemoryError:
        error_kind = "memory"
        error_message = f"Analysis exceeded the memory limit of {memory_limit_mb} MB."
    except SystemError as exc:
        if _is_low_memory_system_error(exc):
            error_kind = "memory"
            error_message = f"Analysis exceeded the memory limit of {memory_limit_mb} MB."
        else:
            error_kind = "error"
            error_message = str(exc) or type(exc).__name__
    except ValueError as exc:
        error_kind = "input"
        error_message = str(exc)
    except Exception as exc:
        error_kind = "error"
        error_message = str(exc) or type(exc).__name__
    finally:
        _restore_memory_limit(previous)
    if error_kind is not None:
        return _worker_error(error_kind, error_message)
    assert response is not None
    return response


def _worker_main(connection: Connection, memory_limit_mb: int) -> None:
    try:
        _preload_analysis_runtime()
    except BaseException:
        connection.close()
        return
    try:
        while True:
            try:
                task = connection.recv()
            except EOFError:
                break
            if task is None:
                break
            connection.send(_execute_worker_task(task, memory_limit_mb))
    except (BrokenPipeError, EOFError, OSError):
        pass
    finally:
        connection.close()


class AnalysisPool:
    """A small lazy pool of spawned workers. Each worker runs one task at a time."""

    def __init__(self, workers: int, timeout_seconds: float, memory_limit_mb: int) -> None:
        if workers < 1:
            raise ValueError("workers must be at least 1")
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
        if memory_limit_mb < 1:
            raise ValueError("memory_limit_mb must be at least 1")
        self.workers = workers
        self.timeout_seconds = timeout_seconds
        self.memory_limit_mb = memory_limit_mb
        start_method = (
            "forkserver" if "forkserver" in multiprocessing.get_all_start_methods() else "spawn"
        )
        self._context: Any = multiprocessing.get_context(start_method)
        if start_method == "forkserver":
            self._context.set_forkserver_preload(["app.services.analysis_registry"])
        self._idle: queue.Queue[_Worker] = queue.Queue()
        self._all: list[_Worker] = []
        self._lock = threading.Lock()
        self._closed = False

    def _start_worker(self) -> _Worker:
        parent_connection, child_connection = self._context.Pipe(duplex=True)
        process = self._context.Process(
            target=_worker_main,
            args=(child_connection, self.memory_limit_mb),
            daemon=True,
        )
        process.start()
        child_connection.close()
        return _Worker(process=process, connection=parent_connection)

    def _stop_worker(self, worker: _Worker) -> None:
        try:
            worker.connection.close()
        except OSError:
            pass
        if worker.process.is_alive():
            worker.process.terminate()
            worker.process.join(timeout=2)
            if worker.process.is_alive():
                worker.process.kill()
                worker.process.join(timeout=2)
        try:
            worker.process.close()
        except ValueError:
            pass

    def _discard(self, worker: _Worker) -> None:
        with self._lock:
            if worker in self._all:
                self._all.remove(worker)
        self._stop_worker(worker)

    def _release(self, worker: _Worker) -> None:
        with self._lock:
            closed = self._closed
        if closed or not worker.process.is_alive():
            self._discard(worker)
        else:
            self._idle.put(worker)

    def _acquire(self, timeout_seconds: float) -> _Worker:
        try:
            worker = self._idle.get_nowait()
        except queue.Empty:
            worker = None
        if worker is not None:
            if worker.process.is_alive():
                return worker
            self._discard(worker)
        with self._lock:
            if self._closed:
                raise AnalysisPoolClosedError("Analysis pool is closed.")
            if len(self._all) < self.workers:
                worker = self._start_worker()
                self._all.append(worker)
                return worker
        try:
            worker = self._idle.get(timeout=timeout_seconds)
        except queue.Empty as exc:
            raise AnalysisTimeoutError("Timed out waiting for an analysis worker.") from exc
        if worker.process.is_alive():
            return worker
        self._discard(worker)
        return self._acquire(timeout_seconds)

    def run(self, task: dict[str, Any], *, timeout_seconds: float | None = None) -> dict[str, Any]:
        timeout = self.timeout_seconds if timeout_seconds is None else timeout_seconds
        worker = self._acquire(timeout)
        try:
            try:
                worker.connection.send(task)
            except (BrokenPipeError, EOFError, OSError) as exc:
                self._discard(worker)
                raise AnalysisWorkerError("Analysis worker stopped unexpectedly.") from exc
            if not worker.connection.poll(timeout):
                self._discard(worker)
                raise AnalysisTimeoutError(f"Analysis timed out after {timeout:g} seconds.")
            try:
                response = worker.connection.recv()
            except (EOFError, OSError) as exc:
                self._discard(worker)
                raise AnalysisWorkerError("Analysis worker stopped unexpectedly.") from exc
        except AnalysisTimeoutError:
            raise
        if not isinstance(response, dict):
            self._discard(worker)
            raise AnalysisWorkerError("Analysis worker returned an invalid response.")
        if response.get("ok") is False and response.get("kind") == "memory":
            self._discard(worker)
        else:
            self._release(worker)
        return response

    def close(self) -> None:
        with self._lock:
            self._closed = True
            workers = list(self._all)
            self._all.clear()
        for worker in workers:
            self._stop_worker(worker)
