import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  clearSurvivalGraphSettings,
  computeSurvivalGraph,
  exportSurvivalGraph,
  getSurvivalGraphSettings,
  saveSurvivalGraphSettings,
  type SurvivalGraphParams,
} from "../api/client";
import {
  DEFAULT_SURVIVAL_STYLE,
  errorMessage,
  type GraphStyleDraft,
  isValidHexColor,
  parseSurvivalGraphStyleDraft,
  styleToDraft,
} from "./graphDefaults";
import GraphExportControls from "./GraphExportControls";
import GraphStyleControls from "./GraphStyleControls";
import PlotlyChart from "./PlotlyChart";

const SETTINGS_FALLBACK =
  "Saved survival graph settings could not be loaded; using defaults.";
const SETTINGS_SAVE_FALLBACK =
  "The survival graph settings could not be saved.";
const SETTINGS_RESET_FALLBACK =
  "The survival graph settings could not be reset to defaults.";
const MAX_SERIES_COLORS = 50;

const DEFAULT_PARAMS: SurvivalGraphParams = {
  confidence_level: 0.95,
  style: DEFAULT_SURVIVAL_STYLE,
};

function parseUnitInterval(text: string): number | null {
  const value = Number(text);
  return Number.isFinite(value) && value > 0 && value < 1 ? value : null;
}

function reconcileSeriesColors(
  colors: string[],
  groupNames: string[],
  fallbackColor: string,
): string[] {
  return groupNames
    .slice(0, MAX_SERIES_COLORS)
    .map((_name, index) => colors[index] ?? fallbackColor);
}

function initialSeriesColors(
  style: SurvivalGraphParams["style"],
  groupNames: string[],
): string[] {
  return reconcileSeriesColors(style.series_colors, groupNames, style.color);
}

export default function SurvivalGraphPanel({
  tableId,
  revision,
}: {
  tableId: number;
  revision: number;
}) {
  const settingsQuery = useQuery({
    queryKey: ["survival-graph-settings", tableId],
    queryFn: () => getSurvivalGraphSettings(tableId),
  });

  if (settingsQuery.isPending) {
    return (
      <section className="card graph-panel">
        <h2>Kaplan-Meier graph</h2>
        <p className="muted">Loading survival graph settings…</p>
      </section>
    );
  }

  return (
    <SurvivalGraphPanelContent
      key={tableId}
      tableId={tableId}
      revision={revision}
      initialParams={settingsQuery.data?.params ?? DEFAULT_PARAMS}
      settingsLoadError={
        settingsQuery.isError
          ? errorMessage(settingsQuery.error, SETTINGS_FALLBACK)
          : null
      }
    />
  );
}

function SurvivalGraphPanelContent({
  tableId,
  revision,
  initialParams,
  settingsLoadError,
}: {
  tableId: number;
  revision: number;
  initialParams: SurvivalGraphParams;
  settingsLoadError: string | null;
}) {
  const queryClient = useQueryClient();
  const [confidenceDraft, setConfidenceDraft] = useState(
    String(initialParams.confidence_level),
  );
  const [tickDraft, setTickDraft] = useState(
    String(initialParams.style.censor_tick_size),
  );
  const [styleDraft, setStyleDraft] = useState<GraphStyleDraft>(() =>
    styleToDraft(initialParams.style),
  );
  const [seriesColors, setSeriesColors] = useState<string[]>(
    initialParams.style.series_colors,
  );
  const [applied, setApplied] = useState<SurvivalGraphParams>(initialParams);
  const [formError, setFormError] = useState<string | null>(null);
  const [settingsError, setSettingsError] = useState<string | null>(null);
  const [savingSettings, setSavingSettings] = useState(false);
  const [resettingSettings, setResettingSettings] = useState(false);

  const resultQuery = useQuery({
    queryKey: ["survival-graph", tableId, revision, applied],
    queryFn: () => computeSurvivalGraph(tableId, applied),
  });
  const data = resultQuery.data;
  const groupNames = data?.groups.map((group) => group.group) ?? [];
  const fallbackColor = isValidHexColor(styleDraft.color)
    ? styleDraft.color
    : "#2f6f9f";
  const resolvedSeriesColors = reconcileSeriesColors(
    seriesColors,
    groupNames,
    fallbackColor,
  );

  const applyParams = (event: FormEvent) => {
    event.preventDefault();
    const confidence = parseUnitInterval(confidenceDraft);
    if (confidence === null) {
      setFormError("Confidence level must be between 0 and 1 (exclusive).");
      return;
    }
    const tickSize = Number(tickDraft);
    if (!Number.isFinite(tickSize) || tickSize <= 0 || tickSize > 0.2) {
      setFormError("Censor tick size must be greater than 0 and at most 0.2.");
      return;
    }
    const parsedStyle = parseSurvivalGraphStyleDraft(styleDraft);
    if (parsedStyle.error !== null) {
      setFormError(parsedStyle.error);
      return;
    }
    const invalidColorIndex = resolvedSeriesColors.findIndex(
      (color) => !isValidHexColor(color),
    );
    if (invalidColorIndex >= 0) {
      const group = groupNames[invalidColorIndex] ?? `Group ${invalidColorIndex + 1}`;
      setFormError(`${group} color must be a six-digit hex color like #2f6f9f.`);
      return;
    }
    const nextParams: SurvivalGraphParams = {
      confidence_level: confidence,
      style: {
        ...parsedStyle.style,
        censor_tick_size: tickSize,
        series_colors: resolvedSeriesColors,
      },
    };
    setSeriesColors(resolvedSeriesColors);
    setFormError(null);
    setSettingsError(null);
    setApplied(nextParams);
    setSavingSettings(true);
    void saveSurvivalGraphSettings(tableId, nextParams)
      .then((saved) => {
        queryClient.setQueryData(["survival-graph-settings", tableId], saved);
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
    void clearSurvivalGraphSettings(tableId)
      .then((cleared) => {
        const defaults = cleared.params;
        setConfidenceDraft(String(defaults.confidence_level));
        setTickDraft(String(defaults.style.censor_tick_size));
        setStyleDraft(styleToDraft(defaults.style));
        setSeriesColors(defaults.style.series_colors);
        setApplied(defaults);
        queryClient.setQueryData(["survival-graph-settings", tableId], cleared);
      })
      .catch((error) => {
        setSettingsError(errorMessage(error, SETTINGS_RESET_FALLBACK));
      })
      .finally(() => {
        setResettingSettings(false);
      });
  };

  const resetStyle = () => {
    setStyleDraft(styleToDraft(DEFAULT_SURVIVAL_STYLE));
    setSeriesColors(
      initialSeriesColors(DEFAULT_SURVIVAL_STYLE, groupNames),
    );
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
          <h2>Kaplan-Meier graph</h2>
          <p className="muted">
            Built on the server from the survival analysis of the current table.
            Each group is a step curve, and short vertical ticks mark censored
            subjects at their survival level.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Updating graph…</span>}
      </div>

      {settingsLoadError && <p className="error">{settingsLoadError}</p>}

      <form onSubmit={applyParams}>
        <div className="table-form-row descriptive-controls">
          <div>
            <label htmlFor="survival-graph-confidence">Confidence level</label>
            <input
              id="survival-graph-confidence"
              type="number"
              min="0.0001"
              max="0.9999"
              step="any"
              value={confidenceDraft}
              onChange={(event) => setConfidenceDraft(event.target.value)}
            />
          </div>
          <div>
            <label htmlFor="survival-graph-tick-size">Censor tick size</label>
            <input
              id="survival-graph-tick-size"
              type="number"
              min="0.001"
              max="0.2"
              step="any"
              value={tickDraft}
              onChange={(event) => setTickDraft(event.target.value)}
            />
          </div>
        </div>

        <GraphStyleControls
          idPrefix="survival-graph"
          draft={styleDraft}
          onChange={setStyleDraft}
          onReset={resetStyle}
          showPointControls={false}
          showLineWidth
          xTitleLabel="Time axis title"
          yTitleLabel="Survival axis title"
        />

        {groupNames.length > 0 && (
          <fieldset className="graph-style-controls">
            <legend>Group colors</legend>
            <div className="graph-style-grid">
              {groupNames.slice(0, MAX_SERIES_COLORS).map((name, index) => {
                const color = resolvedSeriesColors[index] ?? "";
                return (
                  <div className="graph-style-field" key={index}>
                    <label htmlFor={`survival-series-color-${index}`}>
                      {name}
                    </label>
                    <div className="color-input-row">
                      <input
                        id={`survival-series-color-${index}`}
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
      </form>

      {formError && <p className="error">{formError}</p>}
      {settingsError && <p className="error">{settingsError}</p>}
      {resultQuery.isError && <p className="error">{errorMessage(resultQuery.error)}</p>}
      {resultQuery.isLoading && <p>Generating Kaplan-Meier graph…</p>}

      {data && (
        <div className="graph-results">
          <p className="muted">
            Options used: confidence level {data.params.confidence_level}, line
            width {data.params.style.line_width}, censor tick size{" "}
            {data.params.style.censor_tick_size}.
          </p>
          <PlotlyChart figure={data.figure} />
          <GraphExportControls
            tableId={tableId}
            onExport={(params) =>
              exportSurvivalGraph(tableId, data.params, params)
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
