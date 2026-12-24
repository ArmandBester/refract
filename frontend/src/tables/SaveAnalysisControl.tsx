import { useQueryClient } from "@tanstack/react-query";
import { useId, useState } from "react";

import { ApiError, createSavedAnalysis } from "../api/client";

interface SaveAnalysisControlProps {
  tableId: number;
  analysisKey: string;
  params: object;
}

function errorText(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "The analysis could not be saved.";
}

export default function SaveAnalysisControl({
  tableId,
  analysisKey,
  params,
}: SaveAnalysisControlProps) {
  const queryClient = useQueryClient();
  const checkboxId = useId();
  const [pin, setPin] = useState(false);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const handleSave = async () => {
    setError(null);
    setNotice(null);
    setPending(true);
    try {
      const saved = await createSavedAnalysis(tableId, {
        analysis_key: analysisKey,
        params,
        pinned: pin,
      });
      await queryClient.invalidateQueries({
        queryKey: ["saved-analyses", tableId],
      });
      setNotice(`Saved "${saved.title}".`);
    } catch (err) {
      setError(errorText(err));
    } finally {
      setPending(false);
    }
  };

  return (
    <div className="save-analysis-control">
      <label htmlFor={checkboxId} className="inline-check">
        <input
          id={checkboxId}
          type="checkbox"
          checked={pin}
          onChange={(event) => setPin(event.target.checked)}
        />
        Pin to table page
      </label>
      <button type="button" onClick={() => void handleSave()} disabled={pending}>
        {pending ? "Saving…" : "Save analysis"}
      </button>
      {notice && <span className="muted save-analysis-notice">{notice}</span>}
      {error && <span className="error save-analysis-notice">{error}</span>}
    </div>
  );
}
