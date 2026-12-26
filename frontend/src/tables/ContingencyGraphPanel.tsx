import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  computeContingencyGraph,
  exportContingencyGraph,
  getContingencyGraphSettings,
  saveContingencyGraphSettings,
  type ContingencyGraphParams,
} from "../api/client";
import {
  DEFAULT_CONTINGENCY_STYLE,
  errorMessage,
  type GraphStyleDraft,
  isValidHexColor,
  parseGraphStyleDraft,
  styleToDraft,
} from "./graphDefaults";
import GraphExportControls from "./GraphExportControls";
import GraphStyleControls from "./GraphStyleControls";
import PlotlyChart from "./PlotlyChart";

const DEFAULT_PARAMS: ContingencyGraphParams = {
  show_labels: true,
  style: DEFAULT_CONTINGENCY_STYLE,
};

const SETTINGS_FALLBACK =
  "Saved contingency graph settings could not be loaded; using defaults.";
const SETTINGS_SAVE_FALLBACK =
  "The contingency graph settings could not be saved.";
const MAX_SERIES_COLORS = 50;

function initialSeriesColors(
  params: ContingencyGraphParams,
  columnTitles: string[],
): string[] {
  if (columnTitles.length > MAX_SERIES_COLORS) return [];
  return columnTitles.map(
    (_title, index) => params.style.series_colors[index] ?? params.style.color,
  );
}

export default function ContingencyGraphPanel({
  tableId,
  revision,
  columnTitles,
}: {
  tableId: number;
  revision: number;
  columnTitles: string[];
}) {
  const settingsQuery = useQuery({
    queryKey: ["contingency-graph-settings", tableId],
    queryFn: () => getContingencyGraphSettings(tableId),
  });

  if (settingsQuery.isPending) {
    return (
      <section className="card graph-panel">
        <h2>Contingency count graph</h2>
        <p className="muted">Loading contingency graph settings…</p>
      </section>
    );
  }

  return (
    <ContingencyGraphPanelContent
      key={tableId}
      tableId={tableId}
      revision={revision}
      columnTitles={columnTitles}
      initialParams={settingsQuery.data?.params ?? DEFAULT_PARAMS}
      settingsLoadError={
        settingsQuery.isError
          ? errorMessage(settingsQuery.error, SETTINGS_FALLBACK)
          : null
      }
    />
  );
}

function ContingencyGraphPanelContent({
  tableId,
  revision,
  columnTitles,
  initialParams,
  settingsLoadError,
}: {
  tableId: number;
  revision: number;
  columnTitles: string[];
  initialParams: ContingencyGraphParams;
  settingsLoadError: string | null;
}) {
  const queryClient = useQueryClient();
  const [showLabels, setShowLabels] = useState(initialParams.show_labels);
  const [applied, setApplied] = useState<ContingencyGraphParams>(initialParams);
  const [styleDraft, setStyleDraft] = useState<GraphStyleDraft>(() =>
    styleToDraft(initialParams.style),
  );
  const [seriesColors, setSeriesColors] = useState<string[]>(() =>
    initialSeriesColors(initialParams, columnTitles),
  );
  const [formError, setFormError] = useState<string | null>(null);
  const [settingsError, setSettingsError] = useState<string | null>(null);
  const [savingSettings, setSavingSettings] = useState(false);

  const resultQuery = useQuery({
    queryKey: ["contingency-graph", tableId, revision, applied],
    queryFn: () => computeContingencyGraph(tableId, applied),
  });

  const colorEditable = columnTitles.length <= MAX_SERIES_COLORS;

  const applyParams = (event: FormEvent) => {
    event.preventDefault();
    const parsedStyle = parseGraphStyleDraft(styleDraft);
    if (parsedStyle.error !== null) {
      setFormError(parsedStyle.error);
      return;
    }
    if (colorEditable) {
      for (const [index, color] of seriesColors.entries()) {
        if (!isValidHexColor(color)) {
          setFormError(
            `Series ${index + 1} color must be a six-digit hex color like #2f6f9f.`,
          );
          return;
        }
      }
    }
    const nextParams: ContingencyGraphParams = {
      show_labels: showLabels,
      style: {
        ...parsedStyle.style,
        series_colors: colorEditable ? seriesColors : [],
      },
    };
    setFormError(null);
    setSettingsError(null);
    setApplied(nextParams);
    setSavingSettings(true);
    void saveContingencyGraphSettings(tableId, nextParams)
      .then((saved) => {
        queryClient.setQueryData(["contingency-graph-settings", tableId], saved);
      })
      .catch((error) => {
        setSettingsError(errorMessage(error, SETTINGS_SAVE_FALLBACK));
      })
      .finally(() => {
        setSavingSettings(false);
      });
  };

  const resetStyle = () => {
    setStyleDraft(styleToDraft(DEFAULT_CONTINGENCY_STYLE));
    setSeriesColors(
      initialSeriesColors(DEFAULT_PARAMS, columnTitles),
    );
  };

  const updateSeriesColor = (index: number, color: string) => {
    setSeriesColors((current) =>
      current.map((existing, position) =>
        position === index ? color : existing,
      ),
    );
  };

  const data = resultQuery.data;

  return (
    <section className="card graph-panel">
      <div className="row">
        <div>
          <h2>Contingency count graph</h2>
          <p className="muted">
            Built on the server from the current table. Each row is a category on
            the x-axis and each count column is one bar series; bar heights are
            the raw counts from the table.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Updating graph…</span>}
      </div>

      {settingsLoadError && <p className="error">{settingsLoadError}</p>}

      <form onSubmit={applyParams}>
        <div className="table-form-row descriptive-controls">
          <div>
            <label htmlFor="contingency-graph-labels" className="inline-check">
              <input
                id="contingency-graph-labels"
                type="checkbox"
                checked={showLabels}
                onChange={(event) => setShowLabels(event.target.checked)}
              />{" "}
              Show count labels
            </label>
          </div>
        </div>

        <GraphStyleControls
          idPrefix="contingency-graph"
          draft={styleDraft}
          onChange={setStyleDraft}
          onReset={resetStyle}
          showPointControls={false}
        />

        <fieldset className="graph-style-controls">
          <legend>Series colors</legend>
          {colorEditable ? (
            <div className="graph-style-grid">
              {columnTitles.map((title, index) => (
                <div className="graph-style-field" key={index}>
                  <label htmlFor={`contingency-series-color-${index}`}>
                    {title}
                  </label>
                  <input
                    id={`contingency-series-color-${index}`}
                    type="color"
                    value={
                      isValidHexColor(seriesColors[index] ?? "")
                        ? seriesColors[index]
                        : "#000000"
                    }
                    onChange={(event) =>
                      updateSeriesColor(index, event.target.value)
                    }
                  />
                </div>
              ))}
            </div>
          ) : (
            <p className="muted">
              Per-column colors are available for up to {MAX_SERIES_COLORS}{" "}
              count columns; this table uses the base color and repeats it.
            </p>
          )}
        </fieldset>

        <div className="graph-form-actions">
          <button type="submit" disabled={savingSettings}>
            {savingSettings ? "Saving settings…" : "Update graph"}
          </button>
        </div>
      </form>

      {formError && <p className="error">{formError}</p>}
      {settingsError && <p className="error">{settingsError}</p>}
      {resultQuery.isError && <p className="error">{errorMessage(resultQuery.error)}</p>}
      {resultQuery.isLoading && <p>Generating contingency graph…</p>}

      {data && (
        <div className="graph-results">
          <p className="muted">
            Options used: grouped count bars, count labels{" "}
            {data.params.show_labels ? "on" : "off"}, bar color{" "}
            {data.params.style.color}.
          </p>
          <PlotlyChart figure={data.figure} />
          <GraphExportControls
            tableId={tableId}
            onExport={(params) =>
              exportContingencyGraph(tableId, data.params, params)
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
