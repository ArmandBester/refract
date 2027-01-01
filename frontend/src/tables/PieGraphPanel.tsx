import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  clearPieGraphSettings,
  computePieGraph,
  exportPieGraph,
  getPieGraphSettings,
  savePieGraphSettings,
  type PieGraphParams,
  type PieGraphType,
} from "../api/client";
import {
  DEFAULT_PIE_STYLE,
  errorMessage,
  isValidHexColor,
  parseGraphStyleDraft,
  styleToDraft,
  type GraphStyleDraft,
} from "./graphDefaults";
import GraphExportControls from "./GraphExportControls";
import GraphStyleControls from "./GraphStyleControls";
import PlotlyChart from "./PlotlyChart";

const SETTINGS_FALLBACK = "Saved pie graph settings could not be loaded; using defaults.";
const SETTINGS_SAVE_FALLBACK = "The pie graph settings could not be saved.";
const SETTINGS_RESET_FALLBACK = "The pie graph settings could not be reset to defaults.";
const MAX_SERIES_COLORS = 50;

const DEFAULT_PARAMS: PieGraphParams = {
  graph_type: "pie",
  hole: 0.5,
  show_labels: true,
  show_legend: true,
  style: DEFAULT_PIE_STYLE,
};

export default function PieGraphPanel({
  tableId,
  revision,
  readOnly,
}: {
  tableId: number;
  revision: number;
  readOnly?: boolean;
}) {
  const settingsQuery = useQuery({
    queryKey: ["pie-graph-settings", tableId],
    queryFn: () => getPieGraphSettings(tableId),
  });

  if (settingsQuery.isPending) {
    return (
      <section className="card graph-panel">
        <h2>Pie graph</h2>
        <p className="muted">Loading pie graph settings…</p>
      </section>
    );
  }

  return (
    <PieGraphPanelContent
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

function PieGraphPanelContent({
  tableId,
  revision,
  readOnly,
  initialParams,
  settingsLoadError,
}: {
  tableId: number;
  revision: number;
  readOnly?: boolean;
  initialParams: PieGraphParams;
  settingsLoadError: string | null;
}) {
  const queryClient = useQueryClient();
  const [graphTypeDraft, setGraphTypeDraft] = useState<PieGraphType>(
    initialParams.graph_type,
  );
  const [holeDraft, setHoleDraft] = useState(String(initialParams.hole));
  const [showLabelsDraft, setShowLabelsDraft] = useState(initialParams.show_labels);
  const [showLegendDraft, setShowLegendDraft] = useState(initialParams.show_legend);
  const [styleDraft, setStyleDraft] = useState<GraphStyleDraft>(() =>
    styleToDraft(initialParams.style),
  );
  const [seriesColors, setSeriesColors] = useState<string[]>(
    initialParams.style.series_colors,
  );
  const [applied, setApplied] = useState<PieGraphParams>(initialParams);
  const [formError, setFormError] = useState<string | null>(null);
  const [settingsError, setSettingsError] = useState<string | null>(null);
  const [savingSettings, setSavingSettings] = useState(false);
  const [resettingSettings, setResettingSettings] = useState(false);

  const resultQuery = useQuery({
    queryKey: ["pie-graph", tableId, revision, applied],
    queryFn: () => computePieGraph(tableId, applied),
  });
  const data = resultQuery.data;
  const sliceLabels = data?.labels ?? [];
  const resolvedSeriesColors =
    sliceLabels.length > 0
      ? sliceLabels
          .slice(0, MAX_SERIES_COLORS)
          .map((_label, index) => seriesColors[index] ?? styleDraft.color)
      : seriesColors.slice(0, MAX_SERIES_COLORS);

  const applyParams = (event: FormEvent) => {
    event.preventDefault();
    const hole = Number(holeDraft);
    if (!Number.isFinite(hole) || hole <= 0 || hole >= 1) {
      setFormError("Donut hole must be greater than 0 and less than 1.");
      return;
    }
    const parsedStyle = parseGraphStyleDraft(styleDraft);
    if (parsedStyle.error !== null) {
      setFormError(parsedStyle.error);
      return;
    }
    if (resolvedSeriesColors.some((color) => !isValidHexColor(color))) {
      setFormError("Every slice color must be a six-digit hex color like #2f6f9f.");
      return;
    }
    const nextParams: PieGraphParams = {
      graph_type: graphTypeDraft,
      hole,
      show_labels: showLabelsDraft,
      show_legend: showLegendDraft,
      style: { ...parsedStyle.style, series_colors: resolvedSeriesColors },
    };
    setSeriesColors(resolvedSeriesColors);
    setFormError(null);
    setSettingsError(null);
    setApplied(nextParams);
    setSavingSettings(true);
    void savePieGraphSettings(tableId, nextParams)
      .then((saved) => {
        queryClient.setQueryData(["pie-graph-settings", tableId], saved);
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
    void clearPieGraphSettings(tableId)
      .then((cleared) => {
        const defaults = cleared.params;
        setGraphTypeDraft(defaults.graph_type);
        setHoleDraft(String(defaults.hole));
        setShowLabelsDraft(defaults.show_labels);
        setShowLegendDraft(defaults.show_legend);
        setStyleDraft(styleToDraft(defaults.style));
        setSeriesColors(defaults.style.series_colors);
        setApplied(defaults);
        queryClient.setQueryData(["pie-graph-settings", tableId], cleared);
      })
      .catch((error) => {
        setSettingsError(errorMessage(error, SETTINGS_RESET_FALLBACK));
      })
      .finally(() => {
        setResettingSettings(false);
      });
  };

  const resetStyle = () => {
    setStyleDraft(styleToDraft(DEFAULT_PIE_STYLE));
    setSeriesColors(DEFAULT_PIE_STYLE.series_colors);
  };

  const updateSeriesColor = (index: number, color: string) => {
    setSeriesColors(
      resolvedSeriesColors.map((existing, position) =>
        position === index ? color : existing,
      ),
    );
  };

  return (
    <section className="card graph-panel">
      <div className="row">
        <div>
          <h2>Pie graph</h2>
          <p className="muted">
            Built on the server from the parts-of-whole analysis of the current
            table. Each slice shows its share of the total; choose a pie or a
            donut.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Updating graph…</span>}
      </div>

      {settingsLoadError && <p className="error">{settingsLoadError}</p>}

      {!readOnly && (<form onSubmit={applyParams}>
        <div className="table-form-row descriptive-controls">
          <div>
            <label htmlFor="pie-graph-type">Graph type</label>
            <select
              id="pie-graph-type"
              value={graphTypeDraft}
              onChange={(event) => setGraphTypeDraft(event.target.value as PieGraphType)}
            >
              <option value="pie">Pie</option>
              <option value="donut">Donut</option>
            </select>
          </div>
          <div>
            <label htmlFor="pie-graph-hole">Donut hole</label>
            <input
              id="pie-graph-hole"
              type="number"
              min="0.001"
              max="0.999"
              step="any"
              value={holeDraft}
              onChange={(event) => setHoleDraft(event.target.value)}
            />
          </div>
          <div>
            <label htmlFor="pie-graph-show-labels">Slice labels</label>
            <input
              id="pie-graph-show-labels"
              type="checkbox"
              checked={showLabelsDraft}
              onChange={(event) => setShowLabelsDraft(event.target.checked)}
            />
          </div>
          <div>
            <label htmlFor="pie-graph-show-legend">Legend</label>
            <input
              id="pie-graph-show-legend"
              type="checkbox"
              checked={showLegendDraft}
              onChange={(event) => setShowLegendDraft(event.target.checked)}
            />
          </div>
        </div>

        <GraphStyleControls
          idPrefix="pie-graph"
          draft={styleDraft}
          onChange={setStyleDraft}
          onReset={resetStyle}
          showPointControls={false}
        />

        {sliceLabels.length > 0 && (
          <fieldset className="graph-style-controls">
            <legend>Slice colors</legend>
            <div className="graph-style-grid">
              {sliceLabels.slice(0, MAX_SERIES_COLORS).map((name, index) => {
                const color = resolvedSeriesColors[index] ?? "";
                return (
                  <div className="graph-style-field" key={index}>
                    <label htmlFor={`pie-series-color-${index}`}>{name}</label>
                    <div className="color-input-row">
                      <input
                        id={`pie-series-color-${index}`}
                        type="color"
                        value={isValidHexColor(color) ? color : "#000000"}
                        onChange={(event) =>
                          updateSeriesColor(index, event.target.value)
                        }
                      />
                      <input
                        type="text"
                        aria-label={`${name} color hex value`}
                        value={color}
                        maxLength={7}
                        spellCheck={false}
                        onChange={(event) =>
                          updateSeriesColor(index, event.target.value)
                        }
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          </fieldset>
        )}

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
      {resultQuery.isLoading && <p>Generating pie graph…</p>}

      {data && (
        <div className="graph-results">
          <p className="muted">
            Options used: graph type {data.params.graph_type}, donut hole{" "}
            {data.params.hole}, slice labels{" "}
            {data.params.show_labels ? "on" : "off"}, legend{" "}
            {data.params.show_legend ? "on" : "off"}.
          </p>
          <PlotlyChart figure={data.figure} />
          <GraphExportControls
            tableId={tableId}
            onExport={(params) => exportPieGraph(tableId, data.params, params)}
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
