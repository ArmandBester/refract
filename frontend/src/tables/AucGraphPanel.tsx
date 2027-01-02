import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  clearAucGraphSettings,
  computeAucGraph,
  exportAucGraph,
  getAucGraphSettings,
  saveAucGraphSettings,
  type AucGraphParams,
} from "../api/client";
import {
  DEFAULT_AUC_STYLE,
  errorMessage,
  parseAucGraphStyleDraft,
  styleToDraft,
  type GraphStyleDraft,
} from "./graphDefaults";
import GraphExportControls from "./GraphExportControls";
import GraphStyleControls from "./GraphStyleControls";
import PlotlyChart from "./PlotlyChart";

const SETTINGS_FALLBACK = "Saved AUC graph settings could not be loaded; using defaults.";
const SETTINGS_SAVE_FALLBACK = "The AUC graph settings could not be saved.";
const SETTINGS_RESET_FALLBACK = "The AUC graph settings could not be reset to defaults.";

const DEFAULT_PARAMS: AucGraphParams = {
  analysis: {
    baseline: 0,
    x_from: null,
    x_to: null,
    interpolate_boundaries: false,
    normalize: false,
    bootstrap_replicates: 0,
    bootstrap_seed: 0,
    confidence_level: 0.95,
  },
  show_baseline: true,
  show_range: true,
  show_auc_annotation: false,
  style: DEFAULT_AUC_STYLE,
};

export default function AucGraphPanel({
  tableId,
  revision,
  readOnly,
}: {
  tableId: number;
  revision: number;
  readOnly?: boolean;
}) {
  const settingsQuery = useQuery({
    queryKey: ["auc-graph-settings", tableId],
    queryFn: () => getAucGraphSettings(tableId),
  });

  if (settingsQuery.isPending) {
    return (
      <section className="card graph-panel">
        <h2>AUC graph</h2>
        <p className="muted">Loading AUC graph settings…</p>
      </section>
    );
  }

  return (
    <AucGraphPanelContent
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

function AucGraphPanelContent({
  tableId,
  revision,
  readOnly,
  initialParams,
  settingsLoadError,
}: {
  tableId: number;
  revision: number;
  readOnly?: boolean;
  initialParams: AucGraphParams;
  settingsLoadError: string | null;
}) {
  const queryClient = useQueryClient();
  const [baselineDraft, setBaselineDraft] = useState(String(initialParams.analysis.baseline));
  const [xFromDraft, setXFromDraft] = useState(
    initialParams.analysis.x_from === null ? "" : String(initialParams.analysis.x_from),
  );
  const [xToDraft, setXToDraft] = useState(
    initialParams.analysis.x_to === null ? "" : String(initialParams.analysis.x_to),
  );
  const [showBaselineDraft, setShowBaselineDraft] = useState(initialParams.show_baseline);
  const [showRangeDraft, setShowRangeDraft] = useState(initialParams.show_range);
  const [showAucDraft, setShowAucDraft] = useState(initialParams.show_auc_annotation);
  const [styleDraft, setStyleDraft] = useState<GraphStyleDraft>(() =>
    styleToDraft(initialParams.style),
  );
  const [applied, setApplied] = useState<AucGraphParams>(initialParams);
  const [formError, setFormError] = useState<string | null>(null);
  const [settingsError, setSettingsError] = useState<string | null>(null);
  const [savingSettings, setSavingSettings] = useState(false);
  const [resettingSettings, setResettingSettings] = useState(false);

  const resultQuery = useQuery({
    queryKey: ["auc-graph", tableId, revision, applied],
    queryFn: () => computeAucGraph(tableId, applied),
  });
  const data = resultQuery.data;

  const applyParams = (event: FormEvent) => {
    event.preventDefault();
    const baseline = Number(baselineDraft);
    if (!Number.isFinite(baseline)) {
      setFormError("Baseline must be a number.");
      return;
    }
    let xFrom: number | null = null;
    let xTo: number | null = null;
    if (xFromDraft.trim() !== "") {
      xFrom = Number(xFromDraft);
      if (!Number.isFinite(xFrom)) {
        setFormError("X from must be a number.");
        return;
      }
    }
    if (xToDraft.trim() !== "") {
      xTo = Number(xToDraft);
      if (!Number.isFinite(xTo)) {
        setFormError("X to must be a number.");
        return;
      }
    }
    if (xFrom !== null && xTo !== null && xFrom > xTo) {
      setFormError("X from must be less than or equal to X to.");
      return;
    }
    const parsedStyle = parseAucGraphStyleDraft(styleDraft);
    if (parsedStyle.error !== null) {
      setFormError(parsedStyle.error);
      return;
    }
    const nextParams: AucGraphParams = {
      analysis: {
        ...applied.analysis,
        baseline,
        x_from: xFrom,
        x_to: xTo,
      },
      show_baseline: showBaselineDraft,
      show_range: showRangeDraft,
      show_auc_annotation: showAucDraft,
      style: parsedStyle.style,
    };
    setFormError(null);
    setSettingsError(null);
    setApplied(nextParams);
    setSavingSettings(true);
    void saveAucGraphSettings(tableId, nextParams)
      .then((saved) => {
        queryClient.setQueryData(["auc-graph-settings", tableId], saved);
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
    void clearAucGraphSettings(tableId)
      .then((cleared) => {
        const defaults = cleared.params;
        setBaselineDraft(String(defaults.analysis.baseline));
        setXFromDraft(defaults.analysis.x_from === null ? "" : String(defaults.analysis.x_from));
        setXToDraft(defaults.analysis.x_to === null ? "" : String(defaults.analysis.x_to));
        setShowBaselineDraft(defaults.show_baseline);
        setShowRangeDraft(defaults.show_range);
        setShowAucDraft(defaults.show_auc_annotation);
        setStyleDraft(styleToDraft(defaults.style));
        setApplied(defaults);
        queryClient.setQueryData(["auc-graph-settings", tableId], cleared);
      })
      .catch((error) => {
        setSettingsError(errorMessage(error, SETTINGS_RESET_FALLBACK));
      })
      .finally(() => {
        setResettingSettings(false);
      });
  };

  const resetStyle = () => {
    setStyleDraft(styleToDraft(DEFAULT_AUC_STYLE));
  };

  return (
    <section className="card graph-panel">
      <div className="row">
        <div>
          <h2>AUC graph</h2>
          <p className="muted">
            Built on the server from the AUC analysis of the current table. Plots
            the curve with the area shaded to the baseline.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Updating graph…</span>}
      </div>

      {settingsLoadError && <p className="error">{settingsLoadError}</p>}

      {!readOnly && (
        <form onSubmit={applyParams}>
          <div className="table-form-row descriptive-controls">
            <div>
              <label htmlFor="auc-graph-baseline">Baseline</label>
              <input
                id="auc-graph-baseline"
                type="number"
                step="any"
                value={baselineDraft}
                onChange={(event) => setBaselineDraft(event.target.value)}
              />
            </div>
            <div>
              <label htmlFor="auc-graph-x-from">X from</label>
              <input
                id="auc-graph-x-from"
                type="number"
                step="any"
                value={xFromDraft}
                onChange={(event) => setXFromDraft(event.target.value)}
              />
            </div>
            <div>
              <label htmlFor="auc-graph-x-to">X to</label>
              <input
                id="auc-graph-x-to"
                type="number"
                step="any"
                value={xToDraft}
                onChange={(event) => setXToDraft(event.target.value)}
              />
            </div>
            <div>
              <label htmlFor="auc-graph-baseline-line" className="inline-check">
                <input
                  id="auc-graph-baseline-line"
                  type="checkbox"
                  checked={showBaselineDraft}
                  onChange={(event) => setShowBaselineDraft(event.target.checked)}
                />
                Baseline line
              </label>
            </div>
            <div>
              <label htmlFor="auc-graph-range" className="inline-check">
                <input
                  id="auc-graph-range"
                  type="checkbox"
                  checked={showRangeDraft}
                  onChange={(event) => setShowRangeDraft(event.target.checked)}
                />
                X range lines
              </label>
            </div>
            <div>
              <label htmlFor="auc-graph-auc" className="inline-check">
                <input
                  id="auc-graph-auc"
                  type="checkbox"
                  checked={showAucDraft}
                  onChange={(event) => setShowAucDraft(event.target.checked)}
                />
                AUC annotation
              </label>
            </div>
          </div>

          <GraphStyleControls
            idPrefix="auc-graph"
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
        </form>
      )}

      {formError && <p className="error">{formError}</p>}
      {settingsError && <p className="error">{settingsError}</p>}
      {resultQuery.isError && <p className="error">{errorMessage(resultQuery.error)}</p>}
      {resultQuery.isLoading && <p>Generating AUC graph…</p>}

      {data && (
        <div className="graph-results">
          <p className="muted">
            Options used: baseline {data.params.analysis.baseline}; X range{" "}
            {data.params.analysis.x_from === null ? "start" : data.params.analysis.x_from} to{" "}
            {data.params.analysis.x_to === null ? "end" : data.params.analysis.x_to}; baseline line{" "}
            {data.params.show_baseline ? "on" : "off"}; range lines{" "}
            {data.params.show_range ? "on" : "off"}; AUC annotation{" "}
            {data.params.show_auc_annotation ? "on" : "off"}.
          </p>
          <PlotlyChart figure={data.figure} />
          <GraphExportControls
            tableId={tableId}
            onExport={(params) => exportAucGraph(tableId, data.params, params)}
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