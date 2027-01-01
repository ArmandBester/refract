import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  clearBlandAltmanGraphSettings,
  computeBlandAltmanGraph,
  exportBlandAltmanGraph,
  getBlandAltmanGraphSettings,
  saveBlandAltmanGraphSettings,
  type BlandAltmanGraphParams,
} from "../api/client";
import {
  DEFAULT_BLAND_ALTMAN_STYLE,
  errorMessage,
  parseBlandAltmanGraphStyleDraft,
  styleToDraft,
  type GraphStyleDraft,
} from "./graphDefaults";
import GraphExportControls from "./GraphExportControls";
import GraphStyleControls from "./GraphStyleControls";
import PlotlyChart from "./PlotlyChart";

const SETTINGS_FALLBACK =
  "Saved Bland-Altman graph settings could not be loaded; using defaults.";
const SETTINGS_SAVE_FALLBACK = "The Bland-Altman graph settings could not be saved.";
const SETTINGS_RESET_FALLBACK =
  "The Bland-Altman graph settings could not be reset to defaults.";

const DEFAULT_PARAMS: BlandAltmanGraphParams = {
  analysis: {
    confidence_level: 0.95,
    alpha: 0.05,
  },
  show_bias_line: true,
  show_loa_lines: true,
  show_zero_line: true,
  show_annotations: true,
  show_proportional_bias_annotation: false,
  style: DEFAULT_BLAND_ALTMAN_STYLE,
};

export default function BlandAltmanGraphPanel({
  tableId,
  revision,
  readOnly,
}: {
  tableId: number;
  revision: number;
  readOnly?: boolean;
}) {
  const settingsQuery = useQuery({
    queryKey: ["bland-altman-graph-settings", tableId],
    queryFn: () => getBlandAltmanGraphSettings(tableId),
  });

  if (settingsQuery.isPending) {
    return (
      <section className="card graph-panel">
        <h2>Bland-Altman graph</h2>
        <p className="muted">Loading Bland-Altman graph settings…</p>
      </section>
    );
  }

  return (
    <BlandAltmanGraphPanelContent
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

function BlandAltmanGraphPanelContent({
  tableId,
  revision,
  readOnly,
  initialParams,
  settingsLoadError,
}: {
  tableId: number;
  revision: number;
  readOnly?: boolean;
  initialParams: BlandAltmanGraphParams;
  settingsLoadError: string | null;
}) {
  const queryClient = useQueryClient();
  const [confidenceDraft, setConfidenceDraft] = useState(
    String(Number((initialParams.analysis.confidence_level * 100).toPrecision(12))),
  );
  const [alphaDraft, setAlphaDraft] = useState(String(initialParams.analysis.alpha));
  const [showBiasDraft, setShowBiasDraft] = useState(initialParams.show_bias_line);
  const [showLoaDraft, setShowLoaDraft] = useState(initialParams.show_loa_lines);
  const [showZeroDraft, setShowZeroDraft] = useState(initialParams.show_zero_line);
  const [showAnnotationsDraft, setShowAnnotationsDraft] = useState(
    initialParams.show_annotations,
  );
  const [showProportionalDraft, setShowProportionalDraft] = useState(
    initialParams.show_proportional_bias_annotation,
  );
  const [styleDraft, setStyleDraft] = useState<GraphStyleDraft>(() =>
    styleToDraft(initialParams.style),
  );
  const [applied, setApplied] = useState<BlandAltmanGraphParams>(initialParams);
  const [formError, setFormError] = useState<string | null>(null);
  const [settingsError, setSettingsError] = useState<string | null>(null);
  const [savingSettings, setSavingSettings] = useState(false);
  const [resettingSettings, setResettingSettings] = useState(false);

  const resultQuery = useQuery({
    queryKey: ["bland-altman-graph", tableId, revision, applied],
    queryFn: () => computeBlandAltmanGraph(tableId, applied),
  });
  const data = resultQuery.data;

  const applyParams = (event: FormEvent) => {
    event.preventDefault();
    const confidencePercent = Number(confidenceDraft);
    if (
      !Number.isFinite(confidencePercent) ||
      confidencePercent <= 0 ||
      confidencePercent >= 100
    ) {
      setFormError("Confidence level must be between 0 and 100 (exclusive).");
      return;
    }
    const alpha = Number(alphaDraft);
    if (!Number.isFinite(alpha) || alpha <= 0 || alpha >= 1) {
      setFormError("Alpha must be between 0 and 1 (exclusive).");
      return;
    }
    const parsedStyle = parseBlandAltmanGraphStyleDraft(styleDraft);
    if (parsedStyle.error !== null) {
      setFormError(parsedStyle.error);
      return;
    }
    const nextParams: BlandAltmanGraphParams = {
      analysis: {
        confidence_level: confidencePercent / 100,
        alpha,
      },
      show_bias_line: showBiasDraft,
      show_loa_lines: showLoaDraft,
      show_zero_line: showZeroDraft,
      show_annotations: showAnnotationsDraft,
      show_proportional_bias_annotation: showProportionalDraft,
      style: parsedStyle.style,
    };
    setFormError(null);
    setSettingsError(null);
    setApplied(nextParams);
    setSavingSettings(true);
    void saveBlandAltmanGraphSettings(tableId, nextParams)
      .then((saved) => {
        queryClient.setQueryData(["bland-altman-graph-settings", tableId], saved);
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
    void clearBlandAltmanGraphSettings(tableId)
      .then((cleared) => {
        const defaults = cleared.params;
        setConfidenceDraft(
          String(Number((defaults.analysis.confidence_level * 100).toPrecision(12))),
        );
        setAlphaDraft(String(defaults.analysis.alpha));
        setShowBiasDraft(defaults.show_bias_line);
        setShowLoaDraft(defaults.show_loa_lines);
        setShowZeroDraft(defaults.show_zero_line);
        setShowAnnotationsDraft(defaults.show_annotations);
        setShowProportionalDraft(defaults.show_proportional_bias_annotation);
        setStyleDraft(styleToDraft(defaults.style));
        setApplied(defaults);
        queryClient.setQueryData(["bland-altman-graph-settings", tableId], cleared);
      })
      .catch((error) => {
        setSettingsError(errorMessage(error, SETTINGS_RESET_FALLBACK));
      })
      .finally(() => {
        setResettingSettings(false);
      });
  };

  const resetStyle = () => {
    setStyleDraft(styleToDraft(DEFAULT_BLAND_ALTMAN_STYLE));
  };

  return (
    <section className="card graph-panel">
      <div className="row">
        <div>
          <h2>Bland-Altman graph</h2>
          <p className="muted">
            Built on the server from the Bland-Altman analysis of the current
            table. Plots the difference Y - X against the mean of the two
            measurements with bias and limit-of-agreement lines.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Updating graph…</span>}
      </div>

      {settingsLoadError && <p className="error">{settingsLoadError}</p>}

      {!readOnly && (<form onSubmit={applyParams}>
        <div className="table-form-row descriptive-controls">
          <div>
            <label htmlFor="bland-altman-graph-confidence">Confidence level (%)</label>
            <input
              id="bland-altman-graph-confidence"
              type="number"
              min="0.01"
              max="99.99"
              step="any"
              value={confidenceDraft}
              onChange={(event) => setConfidenceDraft(event.target.value)}
            />
          </div>
          <div>
            <label htmlFor="bland-altman-graph-alpha">Alpha</label>
            <input
              id="bland-altman-graph-alpha"
              type="number"
              min="0.0001"
              max="0.9999"
              step="any"
              value={alphaDraft}
              onChange={(event) => setAlphaDraft(event.target.value)}
            />
          </div>
          <div>
            <label htmlFor="bland-altman-graph-bias" className="inline-check">
              <input
                id="bland-altman-graph-bias"
                type="checkbox"
                checked={showBiasDraft}
                onChange={(event) => setShowBiasDraft(event.target.checked)}
              />
              Bias line
            </label>
          </div>
          <div>
            <label htmlFor="bland-altman-graph-loa" className="inline-check">
              <input
                id="bland-altman-graph-loa"
                type="checkbox"
                checked={showLoaDraft}
                onChange={(event) => setShowLoaDraft(event.target.checked)}
              />
              Limit lines
            </label>
          </div>
          <div>
            <label htmlFor="bland-altman-graph-zero" className="inline-check">
              <input
                id="bland-altman-graph-zero"
                type="checkbox"
                checked={showZeroDraft}
                onChange={(event) => setShowZeroDraft(event.target.checked)}
              />
              Zero line
            </label>
          </div>
          <div>
            <label htmlFor="bland-altman-graph-annotations" className="inline-check">
              <input
                id="bland-altman-graph-annotations"
                type="checkbox"
                checked={showAnnotationsDraft}
                onChange={(event) => setShowAnnotationsDraft(event.target.checked)}
              />
              Summary annotation
            </label>
          </div>
          <div>
            <label htmlFor="bland-altman-graph-proportional" className="inline-check">
              <input
                id="bland-altman-graph-proportional"
                type="checkbox"
                checked={showProportionalDraft}
                onChange={(event) => setShowProportionalDraft(event.target.checked)}
              />
              Proportional bias annotation
            </label>
          </div>
        </div>

        <GraphStyleControls
          idPrefix="bland-altman-graph"
          draft={styleDraft}
          onChange={setStyleDraft}
          onReset={resetStyle}
          showPointControls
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
      {resultQuery.isLoading && <p>Generating Bland-Altman graph…</p>}

      {data && (
        <div className="graph-results">
          <p className="muted">
            Options used: confidence level{" "}
            {Number((data.params.analysis.confidence_level * 100).toPrecision(6))}%,
            alpha {data.params.analysis.alpha}, bias line{" "}
            {data.params.show_bias_line ? "on" : "off"}, limit lines{" "}
            {data.params.show_loa_lines ? "on" : "off"}, zero line{" "}
            {data.params.show_zero_line ? "on" : "off"}, summary annotation{" "}
            {data.params.show_annotations ? "on" : "off"}, proportional bias annotation{" "}
            {data.params.show_proportional_bias_annotation ? "on" : "off"}.
          </p>
          <PlotlyChart figure={data.figure} />
          <GraphExportControls
            tableId={tableId}
            onExport={(params) =>
              exportBlandAltmanGraph(tableId, data.params, params)
            }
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
