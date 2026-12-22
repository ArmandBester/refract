import { useState } from "react";

import type {
  PosthocAnalysis,
  PosthocBracketSource,
  SignificanceBracket,
} from "../api/client";
import {
  POSTHOC_ANALYSIS_LABELS,
  POSTHOC_ANALYSES,
  bracketSourceFor,
  isRankPosthoc,
} from "./significance";

function formatConfidencePercent(value: number | undefined): string {
  return String(Number(((value ?? 0.95) * 100).toPrecision(12)));
}

function ConfidenceLevelControl({
  id,
  source,
  onChange,
}: {
  id: string;
  source: PosthocBracketSource;
  onChange: (source: PosthocBracketSource) => void;
}) {
  const [draft, setDraft] = useState(() =>
    formatConfidencePercent(source.params.confidence_level),
  );

  return (
    <div>
      <label htmlFor={id}>Confidence level (%)</label>
      <input
        id={id}
        type="number"
        min="0.01"
        max="99.99"
        step="any"
        value={draft}
        onChange={(event) => {
          const value = event.target.value;
          setDraft(value);
          const confidencePercent = Number(value);
          if (
            !Number.isFinite(confidencePercent) ||
            confidencePercent <= 0 ||
            confidencePercent >= 100
          ) {
            return;
          }
          onChange({
            ...source,
            params: { ...source.params, confidence_level: confidencePercent / 100 },
          });
        }}
        onBlur={() => setDraft(formatConfidencePercent(source.params.confidence_level))}
      />
    </div>
  );
}

export default function SignificanceBracketControls({
  idPrefix,
  source,
  brackets,
  supportsNemenyi,
  groupTitles = [],
  forEffectSize = false,
  forRankInterval = false,
  onChange,
}: {
  idPrefix: string;
  source: PosthocBracketSource | null;
  brackets: SignificanceBracket[];
  supportsNemenyi: boolean;
  groupTitles?: string[];
  forEffectSize?: boolean;
  forRankInterval?: boolean;
  onChange: (source: PosthocBracketSource | null) => void;
}) {
  const intervalMode = forEffectSize || forRankInterval;
  const showAlpha = !intervalMode;
  const analyses = POSTHOC_ANALYSES.filter((analysis) => {
    if (forEffectSize) return !isRankPosthoc(analysis);
    if (forRankInterval) {
      return analysis === "dunn-posthoc" || (supportsNemenyi && analysis === "nemenyi");
    }
    return supportsNemenyi || analysis !== "nemenyi";
  });

  const handleAnalysisChange = (analysis: PosthocAnalysis) => {
    onChange(bracketSourceFor(analysis));
  };

  return (
    <div className="significance-bracket-controls">
      <h3>
        {forEffectSize
          ? "Post-hoc source for effect-size intervals"
          : forRankInterval
            ? "Post-hoc source for mean-rank difference intervals"
            : "Significance brackets from post-hoc results"}
      </h3>
      <div className="table-form-row descriptive-controls">
        <div>
          <label htmlFor={`${idPrefix}-significance-analysis`}>Post-hoc analysis</label>
          <select
            id={`${idPrefix}-significance-analysis`}
            value={source?.analysis ?? ""}
            onChange={(event) => {
              const value = event.target.value;
              if (value === "") {
                onChange(null);
                return;
              }
              handleAnalysisChange(value as PosthocAnalysis);
            }}
          >
            <option value="">None</option>
            {analyses.map((analysis) => (
              <option key={analysis} value={analysis}>
                {POSTHOC_ANALYSIS_LABELS[analysis]}
              </option>
            ))}
          </select>
        </div>
        {source && (
          <>
            {source.analysis === "dunnett" && (
              <div>
                <label htmlFor={`${idPrefix}-significance-control`}>Control group</label>
                <select
                  id={`${idPrefix}-significance-control`}
                  value={String(source.params.control_group_index ?? 0)}
                  disabled={groupTitles.length === 0}
                  onChange={(event) =>
                    onChange({
                      ...source,
                      params: {
                        ...source.params,
                        control_group_index: Number(event.target.value),
                      },
                    })
                  }
                >
                  {groupTitles.length === 0 ? (
                    <option value={String(source.params.control_group_index ?? 0)}>
                      Loading groups…
                    </option>
                  ) : (
                    groupTitles.map((title, index) => (
                      <option key={index} value={String(index)}>
                        {title}
                      </option>
                    ))
                  )}
                </select>
              </div>
            )}
            {showAlpha && (
              <div>
                <label htmlFor={`${idPrefix}-significance-alpha`}>Alpha</label>
                <input
                  id={`${idPrefix}-significance-alpha`}
                  type="number"
                  min="0.000001"
                  max="0.999999"
                  step="any"
                  value={source.params.alpha}
                  onChange={(event) => {
                    const alpha = Number(event.target.value);
                    if (!Number.isFinite(alpha) || alpha <= 0 || alpha >= 1) return;
                    onChange({
                      ...source,
                      params: { ...source.params, alpha },
                    });
                  }}
                />
              </div>
            )}
            {intervalMode && (
              <ConfidenceLevelControl
                key={source.analysis}
                id={`${idPrefix}-significance-confidence`}
                source={source}
                onChange={onChange}
              />
            )}
            {showAlpha && (
              <div>
                <label htmlFor={`${idPrefix}-significance-only`} className="inline-check">
                  <input
                    id={`${idPrefix}-significance-only`}
                    type="checkbox"
                    checked={source.only_significant}
                    onChange={(event) =>
                      onChange({ ...source, only_significant: event.target.checked })
                    }
                  />
                  Only significant comparisons
                </label>
              </div>
            )}
          </>
        )}
      </div>
      {showAlpha && brackets.length > 0 && (
        <ul className="descriptive-notes">
          {brackets.map((bracket) => (
            <li key={`${bracket.group_a_index}:${bracket.group_b_index}`}>
              Category {bracket.group_a_index + 1} vs {bracket.group_b_index + 1}:{" "}
              {bracket.label}
              {typeof bracket.p_value === "number"
                ? ` (p = ${bracket.p_value.toPrecision(4)})`
                : ""}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
