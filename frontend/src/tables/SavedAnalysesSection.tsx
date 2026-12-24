import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import {
  ApiError,
  listSavedAnalyses,
  recomputeStaleSavedAnalyses,
  undoStaleSavedAnalyses,
  type SavedAnalysisRecomputeStaleResult,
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
  const [result, setResult] = useState<SavedAnalysisRecomputeStaleResult | null>(null);
  const [undoing, setUndoing] = useState(false);
  const [undoResult, setUndoResult] = useState<SavedAnalysisRecomputeUndoResult | null>(null);

  const listQuery = useQuery({
    queryKey: ["saved-analyses", tableId, revision],
    queryFn: () => listSavedAnalyses(tableId),
  });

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

  const handleRecomputeStale = async () => {
    setPending(true);
    setActionError(null);
    setUndoResult(null);
    try {
      const response = await recomputeStaleSavedAnalyses(tableId);
      setResult(response);
      await queryClient.invalidateQueries({ queryKey: ["saved-analyses", tableId] });
      await queryClient.invalidateQueries({ queryKey: ["saved-analysis"] });
    } catch (error) {
      setActionError(
        error instanceof ApiError ? error.message : "Stale results could not be recomputed.",
      );
    } finally {
      setPending(false);
    }
  };

  const handleUndo = async () => {
    setUndoing(true);
    setActionError(null);
    try {
      const response = await undoStaleSavedAnalyses(tableId);
      setUndoResult(response);
      setResult((current) => (current ? { ...current, undo_available: false } : current));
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
      {staleCount > 0 && (
        <div className="saved-recompute-toolbar">
          <button type="button" onClick={() => void handleRecomputeStale()} disabled={pending}>
            {pending
              ? "Recomputing…"
              : `Recompute ${staleCount} changed result${staleCount === 1 ? "" : "s"}`}
          </button>
          <span className="muted">
            Updates every stale saved result at once. Old results stay if a recompute fails.
          </span>
        </div>
      )}
      {actionError && <p className="error">{actionError}</p>}
      {result && (
        <div className="saved-recompute-summary" role="status">
          <p>
            <strong>Bulk recompute finished.</strong> {result.recomputed} of {result.total_stale}{" "}
            recomputed, {result.failed} failed, {result.changed} changed.
          </p>
          {result.undo_available && (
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
          {undoResult && (
            <div className="saved-recompute-undo-result">
              <p>
                <strong>Undo finished.</strong> Restored {undoResult.restored} previous result
                {undoResult.restored === 1 ? "" : "s"}
                {undoResult.skipped > 0
                  ? `, skipped ${undoResult.skipped} that changed after the recompute.`
                  : "."}
              </p>
              {undoResult.items.some((item) => item.status === "skipped") && (
                <ul>
                  {undoResult.items
                    .filter((item) => item.status === "skipped")
                    .map((item) => (
                      <li key={item.id}>
                        <strong>{item.title}</strong>: {item.reason}
                      </li>
                    ))}
                </ul>
              )}
            </div>
          )}
          <ul>
            {result.items.map((item) => (
              <li key={item.id}>
                <strong>{item.title}</strong>:{" "}
                {item.status === "failed" ? (
                  <>
                    failed ({item.error}). The old result was kept.
                  </>
                ) : item.changed ? (
                  <>
                    changed in {item.changed_sections.join(", ") || "the result"}. Previous summary:{" "}
                    {item.previous_summary} New summary: {item.summary}
                  </>
                ) : (
                  "recomputed with no change to the result."
                )}
              </li>
            ))}
          </ul>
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
