import { useQuery } from "@tanstack/react-query";

import { ApiError, listSavedAnalyses } from "../api/client";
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

  return (
    <section className="saved-analyses-section">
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
