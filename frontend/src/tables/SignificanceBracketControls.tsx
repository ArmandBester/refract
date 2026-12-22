import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useMemo, useState } from "react";

import type { SignificanceBracket } from "../api/client";
import {
  ANALYSIS_LABELS,
  bracketPairKey,
  bracketsFromComparisons,
  isAnalysisWithComparisons,
  type AnalysisWithComparisons,
} from "./significance";

interface AnalysisCandidate {
  id: string;
  label: string;
  alpha: number;
  comparisons: AnalysisWithComparisons["comparisons"];
}

function isAnalysisQueryKey(
  key: readonly unknown[],
  tableId: number,
  revision: number,
): key is readonly [string, number, number, unknown] {
  return (
    key.length >= 4 &&
    typeof key[0] === "string" &&
    key[0] in ANALYSIS_LABELS &&
    key[1] === tableId &&
    key[2] === revision
  );
}

export default function SignificanceBracketControls({
  tableId,
  revision,
  maxGroups,
  brackets,
  onChange,
}: {
  tableId: number;
  revision: number;
  maxGroups: number;
  brackets: SignificanceBracket[];
  onChange: (brackets: SignificanceBracket[]) => void;
}) {
  const queryClient = useQueryClient();
  const [cacheVersion, setCacheVersion] = useState(0);
  const [selectedId, setSelectedId] = useState("");

  useEffect(() => {
    let scheduled = false;
    const unsubscribe = queryClient.getQueryCache().subscribe((event) => {
      if (!isAnalysisQueryKey(event.query.queryKey, tableId, revision)) return;
      if (scheduled) return;
      scheduled = true;
      queueMicrotask(() => {
        scheduled = false;
        setCacheVersion((version) => version + 1);
      });
    });
    return unsubscribe;
  }, [queryClient, revision, tableId]);

  const analyses = useMemo<AnalysisCandidate[]>(() => {
    void cacheVersion;
    const candidates: AnalysisCandidate[] = [];
    for (const query of queryClient.getQueryCache().getAll()) {
      const key = query.queryKey;
      if (!isAnalysisQueryKey(key, tableId, revision)) continue;
      if (query.state.status !== "success") continue;
      const data: unknown = query.state.data;
      if (!isAnalysisWithComparisons(data)) continue;
      const alpha =
        typeof data.params?.alpha === "number" && Number.isFinite(data.params.alpha)
          ? data.params.alpha
          : 0.05;
      candidates.push({
        id: query.queryHash,
        label: ANALYSIS_LABELS[key[0]] ?? key[0],
        alpha,
        comparisons: data.comparisons,
      });
    }
    return candidates;
  }, [cacheVersion, queryClient, revision, tableId]);

  const selected = analyses.find((analysis) => analysis.id === selectedId) ?? analyses[0];

  const addBrackets = (onlySignificant: boolean) => {
    if (!selected || maxGroups < 2) return;
    const additions = bracketsFromComparisons(
      selected.comparisons,
      selected.alpha,
      maxGroups,
      onlySignificant,
    );
    const merged = new Map(brackets.map((bracket) => [bracketPairKey(bracket), bracket]));
    for (const addition of additions) {
      const key = bracketPairKey(addition);
      if (!merged.has(key)) merged.set(key, addition);
    }
    onChange(Array.from(merged.values()));
  };

  return (
    <div className="significance-bracket-controls">
      <h3>Significance brackets</h3>
      {analyses.length === 0 ? (
        <p className="muted">
          Run a pairwise analysis on this table to add brackets from its results.
        </p>
      ) : (
        <div className="table-form-row descriptive-controls">
          <div>
            <label htmlFor={`significance-source-${tableId}`}>Analysis result</label>
            <select
              id={`significance-source-${tableId}`}
              value={selected?.id ?? ""}
              onChange={(event) => setSelectedId(event.target.value)}
            >
              {analyses.map((analysis) => (
                <option key={analysis.id} value={analysis.id}>
                  {analysis.label} (alpha {analysis.alpha})
                </option>
              ))}
            </select>
          </div>
          <button type="button" onClick={() => addBrackets(true)} disabled={maxGroups < 2}>
            Add significant
          </button>
          <button type="button" onClick={() => addBrackets(false)} disabled={maxGroups < 2}>
            Add all
          </button>
        </div>
      )}
      {brackets.length > 0 && (
        <>
          <ul className="descriptive-notes">
            {brackets.map((bracket) => (
              <li key={bracketPairKey(bracket)}>
                Category {bracket.group_a_index + 1} vs {bracket.group_b_index + 1}:{" "}
                {bracket.label}
                {typeof bracket.p_value === "number"
                  ? ` (p = ${bracket.p_value.toPrecision(4)})`
                  : ""}
              </li>
            ))}
          </ul>
          <button type="button" onClick={() => onChange([])}>
            Clear brackets
          </button>
        </>
      )}
    </div>
  );
}
