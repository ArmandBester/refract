import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";

import {
  ApiError,
  cancelStaleSavedAnalyses,
  getStaleRecomputeJob,
  listSavedAnalyses,
  recomputeSavedAnalysis,
  recomputeStaleSavedAnalyses,
  undoStaleSavedAnalyses,
  type SavedAnalysisRecomputeJob,
  type SavedAnalysisRecomputeUndoResult,
} from "../api/client";
import SavedResultCard from "./SavedResultCard";

function errorText(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "Saved analyses could not be loaded.";
}

export default function SavedAnalysesSection({
  tableId,
  revision,
}: {
  tableId: number;
  revision: number;
}) {
  const queryClient = useQueryClient();
  const [pending, setPending] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const [undoing, setUndoing] = useState(false);
  const [undoResult, setUndoResult] = useState<SavedAnalysisRecomputeUndoResult | null>(null);
  const [itemPending, setItemPending] = useState<number | null>(null);
  const [cancelling, setCancelling] = useState(false);

  const listQuery = useQuery({
    queryKey: ["saved-analyses", tableId, revision],
    queryFn: () => listSavedAnalyses(tableId),
  });

  const jobQuery = useQuery({
    queryKey: ["saved-recompute-job", tableId],
    queryFn: () => getStaleRecomputeJob(tableId),
    refetchInterval: (query) =>
      query.state.data?.status === "running" ? 500 : false,
  });
  const job = jobQuery.data ?? null;
  const jobRunning = job?.status === "running";
  const cancelPending = cancelling || job?.cancel_requested === true;
  const lastRefreshedJob = useRef<SavedAnalysisRecomputeJob | null>(null);

  useEffect(() => {
    if (!job || job.status === "running" || lastRefreshedJob.current === job) return;
    lastRefreshedJob.current = job;
    void queryClient.invalidateQueries({ queryKey: ["saved-analyses", tableId] });
    void queryClient.invalidateQueries({ queryKey: ["saved-analysis"] });
  }, [job, queryClient, tableId]);

  if (listQuery.isLoading) return null;
  if (listQuery.isError) {
    return (
      <section className="saved-analyses-section">
        <p className="error">{errorText(listQuery.error)}</p>
      </section>
    );
  }

  const items = listQuery.data ?? [];
  if (items.length === 0) return null;

  const pinned = items.filter((item) => item.pinned);
  const unpinned = items.filter((item) => !item.pinned);
  const staleCount = items.filter((item) => item.stale).length;
  const savedById = new Map(items.map((item) => [item.id, item]));

  const handleRecomputeStale = async () => {
    setPending(true);
    setActionError(null);
    setUndoResult(null);
    try {
      const response = await recomputeStaleSavedAnalyses(tableId);
      queryClient.setQueryData(["saved-recompute-job", tableId], response);
      if (response.status !== "running") {
        lastRefreshedJob.current = response;
        await queryClient.invalidateQueries({ queryKey: ["saved-analyses", tableId] });
        await queryClient.invalidateQueries({ queryKey: ["saved-analysis"] });
      }
    } catch (error) {
      setActionError(
        error instanceof ApiError ? error.message : "Stale results could not be recomputed.",
      );
    } finally {
      setPending(false);
    }
  };

  const handleItemRecompute = async (id: number) => {
    setItemPending(id);
    setActionError(null);
    try {
      await recomputeSavedAnalysis(id);
      await queryClient.invalidateQueries({ queryKey: ["saved-analyses", tableId] });
      await queryClient.invalidateQueries({ queryKey: ["saved-analysis", id] });
    } catch (error) {
      setActionError(
        error instanceof ApiError ? error.message : "The saved result could not be recomputed.",
      );
    } finally {
      setItemPending(null);
    }
  };

  const handleCancel = async () => {
    setCancelling(true);
    setActionError(null);
    try {
      const response = await cancelStaleSavedAnalyses(tableId);
      queryClient.setQueryData(["saved-recompute-job", tableId], response);
    } catch (error) {
      setActionError(
        error instanceof ApiError ? error.message : "The bulk recompute could not be cancelled.",
      );
    } finally {
      setCancelling(false);
    }
  };

  const handleUndo = async () => {
    setUndoing(true);
    setActionError(null);
    try {
      const response = await undoStaleSavedAnalyses(tableId);
      setUndoResult(response);
      queryClient.setQueryData<SavedAnalysisRecomputeJob | null>(
        ["saved-recompute-job", tableId],
        (current) => (current ? { ...current, undo_available: false } : current),
      );
      await queryClient.invalidateQueries({ queryKey: ["saved-analyses", tableId] });
      await queryClient.invalidateQueries({ queryKey: ["saved-analysis"] });
    } catch (error) {
      setActionError(
        error instanceof ApiError ? error.message : "The bulk recompute could not be undone.",
      );
    } finally {
      setUndoing(false);
    }
  };

  return (
    <section className="saved-analyses-section">
      {(staleCount > 0 || jobRunning) && (
        <div className="saved-recompute-toolbar">
          <button
            type="button"
            onClick={() => void handleRecomputeStale()}
            disabled={pending || jobRunning}
          >
            {pending || jobRunning
              ? "Recomputing…"
              : `Recompute ${staleCount} changed result${staleCount === 1 ? "" : "s"}`}
          </button>
          <span className="muted">
            Updates every stale saved result in the background. Old results stay if a recompute
            fails.
          </span>
        </div>
      )}
      {actionError && <p className="error">{actionError}</p>}
      {job && (job.status === "running" || job.total_stale > 0) && (
        <div className="saved-recompute-summary" role="status">
          {job.status === "running" ? (
            <p>
              <strong>Bulk recompute running.</strong>{" "}
              {job.total_stale > 0
                ? `${job.processed} of ${job.total_stale} finished: ${job.recomputed} recomputed, ${job.failed} failed, ${job.skipped} skipped, ${job.changed} changed.`
                : "Starting…"}
            </p>
          ) : job.status === "cancelled" ? (
            <p>
              <strong>Bulk recompute cancelled.</strong> {job.processed} of {job.total_stale}{" "}
              finished: {job.recomputed} recomputed, {job.failed} failed, {job.skipped} skipped,{" "}
              {job.changed} changed.
            </p>
          ) : job.status === "failed" ? (
            <p>
              <strong>Bulk recompute stopped.</strong> {job.error ?? "An error occurred."}{" "}
              {job.processed} of {job.total_stale} finished.
            </p>
          ) : (
            <p>
              <strong>Bulk recompute finished.</strong> {job.recomputed} of {job.total_stale}{" "}
              recomputed, {job.failed} failed, {job.skipped} skipped, {job.changed} changed.
            </p>
          )}
          {jobRunning && (
            <p className="saved-recompute-cancel">
              <button
                type="button"
                className="secondary"
                onClick={() => void handleCancel()}
                disabled={cancelPending}
              >
                {cancelPending ? "Cancelling…" : "Cancel recompute"}
              </button>
            </p>
          )}
          {!jobRunning && job.undo_available && (
            <p className="saved-recompute-undo">
              <button
                type="button"
                className="secondary"
                onClick={() => void handleUndo()}
                disabled={undoing}
              >
                {undoing ? "Undoing…" : "Undo recompute"}
              </button>
            </p>
          )}
          {undoResult !== null && (
            <p className="saved-recompute-undo-result">
              <strong>Undo finished.</strong> Restored {undoResult.restored} previous result
              {undoResult.restored === 1 ? "" : "s"}.
              {undoResult.skipped > 0 &&
                ` Skipped ${undoResult.skipped} result${undoResult.skipped === 1 ? "" : "s"} that changed or was deleted after the job.`}
            </p>
          )}
          {job.items.length > 0 && (
            <ul>
              {job.items.map((item) => {
                const canRecompute =
                  savedById.get(item.id)?.stale === true &&
                  (item.status === "failed" ||
                    (item.status === "skipped" && item.skip_reason !== "deleted"));
                return (
                  <li key={item.id}>
                    <strong>{item.title}</strong>:{" "}
                    {item.status === "failed"
                      ? `failed (${item.error}). The old result was kept.`
                      : item.status === "skipped"
                        ? item.skip_reason === "deleted"
                          ? "skipped because it was deleted during the job. There is nothing to recompute."
                          : "skipped because it changed during the job."
                        : item.changed
                          ? `changed in ${item.changed_sections.join(", ") || "the result"}. Previous summary: ${item.previous_summary} New summary: ${item.summary}`
                          : "recomputed with no change to the result."}
                    {canRecompute && (
                      <>
                        {" "}
                        <button
                          type="button"
                          className="secondary"
                          onClick={() => void handleItemRecompute(item.id)}
                          disabled={pending || jobRunning || undoing || itemPending === item.id}
                        >
                          {itemPending === item.id ? "Recomputing…" : "Recompute"}
                        </button>
                      </>
                    )}
                  </li>
                );
              })}
            </ul>
          )}
        </div>
      )}
      {pinned.length > 0 && (
        <div className="saved-analyses-group">
          <h2>Pinned results</h2>
          <div className="saved-result-list">
            {pinned.map((item) => (
              <SavedResultCard key={item.id} item={item} />
            ))}
          </div>
        </div>
      )}
      {unpinned.length > 0 && (
        <div className="saved-analyses-group">
          <h2>Saved analyses</h2>
          <div className="saved-result-list">
            {unpinned.map((item) => (
              <SavedResultCard key={item.id} item={item} />
            ))}
          </div>
        </div>
      )}
    </section>
  );
}
