import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import { ApiError, computeSurvival, type SurvivalParams } from "../api/client";
import SaveAnalysisControl from "./SaveAnalysisControl";
import SurvivalResultView from "./SurvivalResultView";

const DEFAULT_PARAMS: SurvivalParams = {
  alpha: 0.05,
  confidence_level: 0.95,
  trend_scores: null,
};

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "Survival analysis could not be computed.";
}

function parseUnitInterval(text: string): number | null {
  const value = Number(text);
  return Number.isFinite(value) && value > 0 && value < 1 ? value : null;
}

export default function SurvivalPanel({
  tableId,
  revision,
}: {
  tableId: number;
  revision: number;
}) {
  const [draftAlpha, setDraftAlpha] = useState("0.05");
  const [draftConfidence, setDraftConfidence] = useState("0.95");
  const [trendDraft, setTrendDraft] = useState<Record<string, string>>({});
  const [applied, setApplied] = useState<SurvivalParams>(DEFAULT_PARAMS);
  const [formError, setFormError] = useState<string | null>(null);

  const resultQuery = useQuery({
    queryKey: ["survival", tableId, revision, applied],
    queryFn: () => computeSurvival(tableId, applied),
  });
  const groupNames = resultQuery.data?.curves.map((curve) => curve.group) ?? [];

  const applyParams = (event: FormEvent) => {
    event.preventDefault();
    const alpha = parseUnitInterval(draftAlpha);
    if (alpha === null) {
      setFormError("Alpha must be between 0 and 1 (exclusive).");
      return;
    }
    const confidence = parseUnitInterval(draftConfidence);
    if (confidence === null) {
      setFormError("Confidence level must be between 0 and 1 (exclusive).");
      return;
    }
    const trendScores: Record<string, number> = {};
    const nextTrendDraft: Record<string, string> = {};
    for (const [index, group] of groupNames.entries()) {
      const text = trendDraft[group] ?? String(index + 1);
      const score = Number(text);
      if (text.trim() === "" || !Number.isFinite(score)) {
        setFormError(`Trend score for ${group} must be a finite number.`);
        return;
      }
      trendScores[group] = score;
      nextTrendDraft[group] = String(score);
    }
    setTrendDraft(nextTrendDraft);
    setFormError(null);
    setApplied({ alpha, confidence_level: confidence, trend_scores: trendScores });
  };

  return (
    <section className="card descriptive-panel">
      <div className="row">
        <div>
          <h2>Survival analysis</h2>
          <p className="muted">
            The first column holds time, the second holds the event indicator (1 = event, 0 =
            censored), and the optional third column holds the group (blank groups join a group
            named All). Reports Kaplan-Meier curves with medians and restricted mean survival
            time, and the log-rank test across groups.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Recalculating…</span>}
      </div>

      <form className="table-form-row descriptive-controls" onSubmit={applyParams}>
        <div>
          <label htmlFor="survival-alpha">Alpha</label>
          <input
            id="survival-alpha"
            type="number"
            min="0.0001"
            max="0.9999"
            step="any"
            value={draftAlpha}
            onChange={(event) => setDraftAlpha(event.target.value)}
          />
        </div>
        <div>
          <label htmlFor="survival-confidence">Confidence level</label>
          <input
            id="survival-confidence"
            type="number"
            min="0.0001"
            max="0.9999"
            step="any"
            value={draftConfidence}
            onChange={(event) => setDraftConfidence(event.target.value)}
          />
        </div>
        {groupNames.map((group, index) => (
          <div key={group}>
            <label htmlFor={`survival-trend-score-${index}`}>
              Trend score: {group}
            </label>
            <input
              id={`survival-trend-score-${index}`}
              type="number"
              step="any"
              value={trendDraft[group] ?? String(index + 1)}
              onChange={(event) =>
                setTrendDraft((draft) => ({
                  ...draft,
                  [group]: event.target.value,
                }))
              }
            />
          </div>
        ))}
        <button type="submit">Recalculate</button>
      </form>

      {formError && <p className="error">{formError}</p>}
      {resultQuery.isError && <p className="error">{errorMessage(resultQuery.error)}</p>}
      {resultQuery.isLoading && <p>Computing survival analysis…</p>}

      {resultQuery.data && (
        <>
          <SaveAnalysisControl
            tableId={tableId}
            analysisKey="survival"
            params={resultQuery.data.params}
          />
          <SurvivalResultView result={resultQuery.data} />
        </>
      )}
    </section>
  );
}
