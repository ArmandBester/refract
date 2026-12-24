import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  ApiError,
  deleteSavedAnalysis,
  getSavedAnalysis,
  recomputeSavedAnalysis,
  updateSavedAnalysis,
  type SavedAnalysisSummary,
} from "../api/client";
import { renderSavedResult } from "./savedAnalysisRegistry";

function errorText(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "The saved analysis could not be updated.";
}

function timestampLabel(value: string): string {
  return value.replace("T", " ").slice(0, 16);
}

export default function SavedResultCard({
  item,
}: {
  item: SavedAnalysisSummary;
}) {
  const queryClient = useQueryClient();
  const [expanded, setExpanded] = useState(false);
  const [pending, setPending] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [renaming, setRenaming] = useState(false);
  const [titleDraft, setTitleDraft] = useState(item.title);

  const detailQuery = useQuery({
    queryKey: ["saved-analysis", item.id],
    queryFn: () => getSavedAnalysis(item.id),
    enabled: expanded,
  });

  const refreshList = () =>
    queryClient.invalidateQueries({
      queryKey: ["saved-analyses", item.table_id],
    });

  const runAction = async (name: string, action: () => Promise<void>) => {
    setError(null);
    setNotice(null);
    setPending(name);
    try {
      await action();
    } catch (err) {
      setError(errorText(err));
    } finally {
      setPending(null);
    }
  };

  const handlePin = () =>
    runAction("pin", async () => {
      await updateSavedAnalysis(item.id, { pinned: !item.pinned });
      await refreshList();
      setNotice(item.pinned ? "Unpinned." : "Pinned to table page.");
    });

  const handleRename = (event: FormEvent) => {
    event.preventDefault();
    if (!titleDraft.trim()) {
      setError("Title cannot be blank.");
      return;
    }
    void runAction("rename", async () => {
      await updateSavedAnalysis(item.id, { title: titleDraft.trim() });
      await refreshList();
      setRenaming(false);
      setNotice("Title saved.");
    });
  };

  const handleRecompute = () =>
    runAction("recompute", async () => {
      await recomputeSavedAnalysis(item.id);
      await queryClient.invalidateQueries({
        queryKey: ["saved-analysis", item.id],
      });
      await refreshList();
      setNotice("Recomputed from the current table.");
    });

  const handleDelete = () => {
    if (!window.confirm(`Delete saved analysis "${item.title}"?`)) return;
    void runAction("delete", async () => {
      await deleteSavedAnalysis(item.id);
      await queryClient.removeQueries({
        queryKey: ["saved-analysis", item.id],
      });
      await refreshList();
    });
  };

  const busy = pending !== null;

  return (
    <article className={`saved-result-card${item.pinned ? " saved-result-pinned" : ""}`}>
      <div className="saved-result-header">
        <div>
          <div className="saved-result-title-row">
            <h3>{item.title}</h3>
            {item.pinned && <span className="saved-result-badge">Pinned</span>}
            {item.stale && (
              <span className="saved-result-badge saved-result-stale">Table changed</span>
            )}
          </div>
          <p className="muted saved-result-meta">
            {item.analysis_label} · updated {timestampLabel(item.updated_at)}
          </p>
        </div>
        <div className="saved-result-actions">
          <button
            type="button"
            className="secondary"
            onClick={() => setExpanded((value) => !value)}
          >
            {expanded ? "Hide result" : "View result"}
          </button>
          <button type="button" className="secondary" onClick={() => void handlePin()} disabled={busy}>
            {pending === "pin" ? "Saving…" : item.pinned ? "Unpin" : "Pin"}
          </button>
          <button
            type="button"
            className="secondary"
            onClick={() => {
              setTitleDraft(item.title);
              setRenaming((value) => !value);
            }}
            disabled={busy}
          >
            Rename
          </button>
          <button
            type="button"
            className="secondary"
            onClick={() => void handleRecompute()}
            disabled={busy}
          >
            {pending === "recompute" ? "Recomputing…" : "Recompute"}
          </button>
          <button
            type="button"
            className="secondary"
            onClick={handleDelete}
            disabled={busy}
          >
            {pending === "delete" ? "Deleting…" : "Delete"}
          </button>
        </div>
      </div>

      {renaming && (
        <form className="saved-result-rename" onSubmit={handleRename}>
          <label htmlFor={`saved-title-${item.id}`}>Title</label>
          <input
            id={`saved-title-${item.id}`}
            value={titleDraft}
            maxLength={200}
            onChange={(event) => setTitleDraft(event.target.value)}
          />
          <button type="submit" disabled={busy}>
            Save title
          </button>
          <button
            type="button"
            className="secondary"
            onClick={() => setRenaming(false)}
            disabled={busy}
          >
            Cancel
          </button>
        </form>
      )}

      <p className="saved-result-summary">{item.summary}</p>
      {notice && <p className="muted saved-result-notice">{notice}</p>}
      {error && <p className="error">{error}</p>}

      {expanded && (
        <div className="saved-result-body">
          {detailQuery.isLoading && <p>Loading saved result…</p>}
          {detailQuery.isError && (
            <p className="error">
              {detailQuery.error instanceof ApiError
                ? detailQuery.error.message
                : "The saved result could not be loaded."}
            </p>
          )}
          {detailQuery.data && (
            <>
              {renderSavedResult(item.analysis_key, detailQuery.data.result) ?? (
                <p className="muted">
                  A full result view is not available for this saved analysis yet.
                  Reopen the analysis panel to see full details.
                </p>
              )}
            </>
          )}
        </div>
      )}
    </article>
  );
}
