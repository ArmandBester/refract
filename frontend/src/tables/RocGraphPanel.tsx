import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  clearRocGraphSettings,
  computeRocGraph,
  exportRocGraph,
  getRocGraphSettings,
  saveRocGraphSettings,
  type RocGraphParams,
} from "../api/client";
import {
  DEFAULT_ROC_STYLE,
  errorMessage,
  parseRocGraphStyleDraft,
  styleToDraft,
  type GraphStyleDraft,
} from "./graphDefaults";
import GraphExportControls from "./GraphExportControls";
import GraphStyleControls from "./GraphStyleControls";
import PlotlyChart from "./PlotlyChart";

const SETTINGS_FALLBACK = "Saved ROC graph settings could not be loaded; using defaults.";
const SETTINGS_SAVE_FALLBACK = "The ROC graph settings could not be saved.";
const SETTINGS_RESET_FALLBACK = "The ROC graph settings could not be reset to defaults.";

const DEFAULT_PARAMS: RocGraphParams = {
  analysis: {
    positive_group: 1,
    negative_group: 0,
    alpha: 0.05,
    confidence_level: 0.95,
  },
  show_diagonal: true,
  show_auc_annotation: false,
  style: DEFAULT_ROC_STYLE,
};

export default function RocGraphPanel({
  tableId,
  revision,
  readOnly,
}: {
  tableId: number;
  revision: number;
  readOnly?: boolean;
}) {
  const settingsQuery = useQuery({
    queryKey: ["roc-graph-settings", tableId],
    queryFn: () => getRocGraphSettings(tableId),
  });

  if (settingsQuery.isPending) {
    return (
      <section className="card graph-panel">
        <h2>ROC graph</h2>
        <p className="muted">Loading ROC graph settings…</p>
      </section>
    );
  }

  return (
    <RocGraphPanelContent
      key={tableId}
      tableId={tableId}
      revision={revision}
      readOnly={readOnly}
      initialParams={settingsQuery.data?.params ?? DEFAULT_PARAMS}
      settingsLoadError={
        settingsQuery.isError
          ? errorMessage(settingsQuery.error, SETTINGS_FALLBACK)
          : null
      }
    />
  );
}

function RocGraphPanelContent({
  tableId,
  revision,
  readOnly,
  initialParams,
  settingsLoadError,
}: {
  tableId: number;
  revision: number;
  readOnly?: boolean;
  initialParams: RocGraphParams;
  settingsLoadError: string | null;
}) {
  const queryClient = useQueryClient();
  const [positiveGroupDraft, setPositiveGroupDraft] = useState(
    String(initialParams.analysis.positive_group),
  );
  const [negativeGroupDraft, setNegativeGroupDraft] = useState(
    String(initialParams.analysis.negative_group),
  );
  const [confidenceDraft, setConfidenceDraft] = useState(
    String(Number((initialParams.analysis.confidence_level * 100).toPrecision(12))),
  );
  const [alphaDraft, setAlphaDraft] = useState(String(initialParams.analysis.alpha));
  const [showDiagonalDraft, setShowDiagonalDraft] = useState(initialParams.show_diagonal);
  const [showAucDraft, setShowAucDraft] = useState(initialParams.show_auc_annotation);
  const [styleDraft, setStyleDraft] = useState<GraphStyleDraft>(() =>
    styleToDraft(initialParams.style),
  );
  const [applied, setApplied] = useState<RocGraphParams>(initialParams);
  const [formError, setFormError] = useState<string | null>(null);
  const [settingsError, setSettingsError] = useState<string | null>(null);
  const [savingSettings, setSavingSettings] = useState(false);
  const [resettingSettings, setResettingSettings] = useState(false);

  const resultQuery = useQuery({
    queryKey: ["roc-graph", tableId, revision, applied],
    queryFn: () => computeRocGraph(tableId, applied),
  });
  const data = resultQuery.data;
  const groups = data?.groups ?? [];

  const applyParams = (event: FormEvent) => {
    event.preventDefault();
    const positiveGroup = Number(positiveGroupDraft);
    const negativeGroup = Number(negativeGroupDraft);
    const confidencePercent = Number(confidenceDraft);
    const alpha = Number(alphaDraft);
    if (
      !Number.isInteger(positiveGroup) ||
      !Number.isInteger(negativeGroup) ||
      positiveGroup < 0 ||
      negativeGroup < 0
    ) {
      setFormError("Choose two groups.");
      return;
    }
    if (positiveGroup === negativeGroup) {
      setFormError("Choose two different groups for Positive and Negative.");
      return;
    }
    if (
      !Number.isFinite(confidencePercent) ||
      confidencePercent <= 0 ||
      confidencePercent >= 100
    ) {
      setFormError("Confidence level must be between 0 and 100 (exclusive).");
      return;
    }
    if (!Number.isFinite(alpha) || alpha <= 0 || alpha >= 1) {
      setFormError("Alpha must be between 0 and 1 (exclusive).");
      return;
    }
    const parsedStyle = parseRocGraphStyleDraft(styleDraft);
    if (parsedStyle.error !== null) {
      setFormError(parsedStyle.error);
      return;
    }
    const nextParams: RocGraphParams = {
      analysis: {
        positive_group: positiveGroup,
        negative_group: negativeGroup,
        alpha,
        confidence_level: confidencePercent / 100,
      },
      show_diagonal: showDiagonalDraft,
      show_auc_annotation: showAucDraft,
      style: parsedStyle.style,
    };
    setFormError(null);
    setSettingsError(null);
    setApplied(nextParams);
    setSavingSettings(true);
    void saveRocGraphSettings(tableId, nextParams)
      .then((saved) => {
        queryClient.setQueryData(["roc-graph-settings", tableId], saved);
      })
      .catch((error) => {
        setSettingsError(errorMessage(error, SETTINGS_SAVE_FALLBACK));
      })
      .finally(() => {
        setSavingSettings(false);
      });
  };

  const resetToDefaults = () => {
    setFormError(null);
    setSettingsError(null);
    setResettingSettings(true);
    void clearRocGraphSettings(tableId)
      .then((cleared) => {
        const defaults = cleared.params;
        setPositiveGroupDraft(String(defaults.analysis.positive_group));
        setNegativeGroupDraft(String(defaults.analysis.negative_group));
        setConfidenceDraft(
          String(Number((defaults.analysis.confidence_level * 100).toPrecision(12))),
        );
        setAlphaDraft(String(defaults.analysis.alpha));
        setShowDiagonalDraft(defaults.show_diagonal);
        setShowAucDraft(defaults.show_auc_annotation);
        setStyleDraft(styleToDraft(defaults.style));
        setApplied(defaults);
        queryClient.setQueryData(["roc-graph-settings", tableId], cleared);
      })
      .catch((error) => {
        setSettingsError(errorMessage(error, SETTINGS_RESET_FALLBACK));
      })
      .finally(() => {
        setResettingSettings(false);
      });
  };

  const resetStyle = () => {
    setStyleDraft(styleToDraft(DEFAULT_ROC_STYLE));
  };

  return (
    <section className="card graph-panel">
      <div className="row">
        <div>
          <h2>ROC graph</h2>
          <p className="muted">
            Built on the server from the ROC analysis of the current table. Plots
            sensitivity against 1 - specificity with a diagonal chance line.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Updating graph…</span>}
      </div>

      {settingsLoadError && <p className="error">{settingsLoadError}</p>}

      {!readOnly && (<form onSubmit={applyParams}>
        <div className="table-form-row descriptive-controls">
          <div>
            <label htmlFor="roc-graph-positive">Positive (case) group</label>
            <select
              id="roc-graph-positive"
              value={positiveGroupDraft}
              onChange={(event) => setPositiveGroupDraft(event.target.value)}
            >
              {groups.length === 0 && (
                <option value={positiveGroupDraft}>Group {positiveGroupDraft}</option>
              )}
              {groups.map((group) => (
                <option key={group.group_index} value={String(group.group_index)}>
                  {group.title}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="roc-graph-negative">Negative (control) group</label>
            <select
              id="roc-graph-negative"
              value={negativeGroupDraft}
              onChange={(event) => setNegativeGroupDraft(event.target.value)}
            >
              {groups.length === 0 && (
                <option value={negativeGroupDraft}>Group {negativeGroupDraft}</option>
              )}
              {groups.map((group) => (
                <option key={group.group_index} value={String(group.group_index)}>
                  {group.title}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="roc-graph-confidence">Confidence level (%)</label>
            <input
              id="roc-graph-confidence"
              type="number"
              min="0.01"
              max="99.99"
              step="any"
              value={confidenceDraft}
              onChange={(event) => setConfidenceDraft(event.target.value)}
            />
          </div>
          <div>
            <label htmlFor="roc-graph-alpha">Alpha</label>
            <input
              id="roc-graph-alpha"
              type="number"
              min="0.0001"
              max="0.9999"
              step="any"
              value={alphaDraft}
              onChange={(event) => setAlphaDraft(event.target.value)}
            />
          </div>
          <div>
            <label htmlFor="roc-graph-diagonal" className="inline-check">
              <input
                id="roc-graph-diagonal"
                type="checkbox"
                checked={showDiagonalDraft}
                onChange={(event) => setShowDiagonalDraft(event.target.checked)}
              />
              Chance diagonal
            </label>
          </div>
          <div>
            <label htmlFor="roc-graph-auc" className="inline-check">
              <input
                id="roc-graph-auc"
                type="checkbox"
                checked={showAucDraft}
                onChange={(event) => setShowAucDraft(event.target.checked)}
              />
              AUC annotation
            </label>
          </div>
        </div>

        <GraphStyleControls
          idPrefix="roc-graph"
          draft={styleDraft}
          onChange={setStyleDraft}
          onReset={resetStyle}
          showPointControls={false}
          showLineWidth
        />

        <div className="graph-form-actions graph-export-actions">
          <button type="submit" disabled={savingSettings || resettingSettings}>
            {savingSettings ? "Saving settings…" : "Update graph"}
          </button>
          <button
            type="button"
            className="secondary"
            disabled={savingSettings || resettingSettings}
            onClick={resetToDefaults}
          >
            {resettingSettings ? "Resetting…" : "Reset to defaults"}
          </button>
        </div>
      </form>)}

      {formError && <p className="error">{formError}</p>}
      {settingsError && <p className="error">{settingsError}</p>}
      {resultQuery.isError && <p className="error">{errorMessage(resultQuery.error)}</p>}
      {resultQuery.isLoading && <p>Generating ROC graph…</p>}

      {data && (
        <div className="graph-results">
          <p className="muted">
            Options used: positive group &quot;
            {data.groups.find(
              (group) => group.group_index === data.params.analysis.positive_group,
            )?.title ?? `Group ${data.params.analysis.positive_group}`}
            &quot;, negative group &quot;
            {data.groups.find(
              (group) => group.group_index === data.params.analysis.negative_group,
            )?.title ?? `Group ${data.params.analysis.negative_group}`}
            &quot;, confidence level{" "}
            {Number((data.params.analysis.confidence_level * 100).toPrecision(6))}%,
            alpha {data.params.analysis.alpha}, chance diagonal{" "}
            {data.params.show_diagonal ? "on" : "off"}, AUC annotation{" "}
            {data.params.show_auc_annotation ? "on" : "off"}.
          </p>
          <PlotlyChart figure={data.figure} />
          <GraphExportControls
            tableId={tableId}
            onExport={(params) => exportRocGraph(tableId, data.params, params)}
          />
          {data.notes.length > 0 && (
            <ul className="descriptive-notes">
              {data.notes.map((note, index) => (
                <li key={index}>{note}</li>
              ))}
            </ul>
          )}
        </div>
      )}
    </section>
  );
}
