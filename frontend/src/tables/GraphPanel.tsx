import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  computeColumnGraph,
  exportColumnGraph,
  getColumnGraphSettings,
  saveColumnGraphSettings,
  type BarStatistic,
  type ColumnGraphParams,
  type ColumnGraphType,
  type ErrorBarType,
  type PosthocBracketSource,
} from "../api/client";
import {
  collectGraphNotes,
  confidencePercentDraft,
  DEFAULT_COLUMN_STYLE,
  errorBarLabel,
  errorMessage,
  formatPercent,
  type GraphStyleDraft,
  parseGraphStyleDraft,
  styleToDraft,
} from "./graphDefaults";
import GraphExportControls from "./GraphExportControls";
import GraphStyleControls from "./GraphStyleControls";
import PlotlyChart from "./PlotlyChart";
import SignificanceBracketControls from "./SignificanceBracketControls";
import { isRankPosthoc, rankIntervalSummary } from "./significance";

const DEFAULT_PARAMS: ColumnGraphParams = {
  graph_type: "dot",
  bar_statistic: "mean",
  error_bar: "sd",
  confidence_level: 0.95,
  frequency_bins: 10,
  show_labels: true,
  significance_brackets: [],
  bracket_source: null,
  style: DEFAULT_COLUMN_STYLE,
};

const SETTINGS_FALLBACK = "Saved graph settings could not be loaded; using defaults.";
const SETTINGS_SAVE_FALLBACK = "The graph settings could not be saved.";

interface DraftParams {
  graphType: ColumnGraphType;
  barStatistic: BarStatistic;
  errorBar: ErrorBarType;
  confidencePercent: string;
  frequencyBins: string;
  showLabels: boolean;
  bracketSource: PosthocBracketSource | null;
}

function draftFromParams(params: ColumnGraphParams): DraftParams {
  return {
    graphType: params.graph_type,
    barStatistic: params.bar_statistic,
    errorBar: params.error_bar,
    confidencePercent: confidencePercentDraft(params.confidence_level),
    frequencyBins: String(params.frequency_bins),
    showLabels: params.show_labels,
    bracketSource: params.bracket_source ?? null,
  };
}

function graphTypeLabel(graphType: ColumnGraphType): string {
  if (graphType === "dot") return "dot plot";
  if (graphType === "bar") return "bar chart";
  if (graphType === "box") return "box-and-whisker plot";
  if (graphType === "violin") return "violin plot";
  if (graphType === "qq") return "QQ plot";
  if (graphType === "effect-size") return "effect-size interval plot";
  if (graphType === "rank-interval") return "mean-rank difference interval plot";
  return "frequency histogram";
}

export default function GraphPanel({
  tableId,
  revision,
  readOnly,
}: {
  tableId: number;
  revision: number;
  readOnly?: boolean;
}) {
  const settingsQuery = useQuery({
    queryKey: ["column-graph-settings", tableId],
    queryFn: () => getColumnGraphSettings(tableId),
  });

  if (settingsQuery.isPending) {
    return (
      <section className="card graph-panel">
        <h2>Graph</h2>
        <p className="muted">Loading graph settings…</p>
      </section>
    );
  }

  return (
    <ColumnGraphPanelContent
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

function ColumnGraphPanelContent({
  tableId,
  revision,
  readOnly,
  initialParams,
  settingsLoadError,
}: {
  tableId: number;
  revision: number;
  readOnly?: boolean;
  initialParams: ColumnGraphParams;
  settingsLoadError: string | null;
}) {
  const queryClient = useQueryClient();
  const [draft, setDraft] = useState<DraftParams>(() =>
    draftFromParams(initialParams),
  );
  const [applied, setApplied] = useState<ColumnGraphParams>(initialParams);
  const [styleDraft, setStyleDraft] = useState<GraphStyleDraft>(() =>
    styleToDraft(initialParams.style),
  );
  const [formError, setFormError] = useState<string | null>(null);
  const [settingsError, setSettingsError] = useState<string | null>(null);
  const [savingSettings, setSavingSettings] = useState(false);

  const resultQuery = useQuery({
    queryKey: ["column-graph", tableId, revision, applied],
    queryFn: () => computeColumnGraph(tableId, applied),
  });

  const applyParams = (event: FormEvent) => {
    event.preventDefault();
    const confidencePercent = Number(draft.confidencePercent);
    if (
      !Number.isFinite(confidencePercent) ||
      confidencePercent <= 0 ||
      confidencePercent >= 100
    ) {
      setFormError("Confidence level must be between 0 and 100 (exclusive).");
      return;
    }
    if (draft.barStatistic === "median" && draft.errorBar !== "none") {
      setFormError("Choose no error bars when using median bars.");
      return;
    }
    const frequencyBins = Number(draft.frequencyBins);
    if (!Number.isInteger(frequencyBins) || frequencyBins < 1 || frequencyBins > 200) {
      setFormError("Frequency bins must be an integer from 1 to 200.");
      return;
    }
    const parsedStyle = parseGraphStyleDraft(styleDraft);
    if (parsedStyle.error !== null) {
      setFormError(parsedStyle.error);
      return;
    }
    const nextParams: ColumnGraphParams = {
      graph_type: draft.graphType,
      bar_statistic: draft.barStatistic,
      error_bar: draft.errorBar,
      confidence_level: confidencePercent / 100,
      frequency_bins: frequencyBins,
      show_labels: draft.showLabels,
      significance_brackets: [],
      bracket_source: draft.bracketSource,
      style: parsedStyle.style,
    };
    setFormError(null);
    setSettingsError(null);
    setApplied(nextParams);
    setSavingSettings(true);
    void saveColumnGraphSettings(tableId, nextParams)
      .then((saved) => {
        queryClient.setQueryData(["column-graph-settings", tableId], saved);
      })
      .catch((error) => {
        setSettingsError(errorMessage(error, SETTINGS_SAVE_FALLBACK));
      })
      .finally(() => {
        setSavingSettings(false);
      });
  };

  const data = resultQuery.data;
  const notes = data ? collectGraphNotes(data.notes, data.columns) : [];

  return (
    <section className="card graph-panel">
      <div className="row">
        <div>
          <h2>Graph</h2>
          <p className="muted">
            Built on the server from the saved table as a Plotly figure. Editing cells
            updates the graph after each save.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Updating graph…</span>}
      </div>

      {settingsLoadError && <p className="error">{settingsLoadError}</p>}

      {!readOnly && (<form onSubmit={applyParams}>
        <div className="table-form-row descriptive-controls">
          <div>
            <label htmlFor="graph-type">Graph type</label>
            <select
              id="graph-type"
              value={draft.graphType}
              onChange={(event) => {
                const graphType = event.target.value as ColumnGraphType;
                const rankBasedSource = isRankPosthoc(draft.bracketSource?.analysis);
                let bracketSource = draft.bracketSource;
                if (graphType === "qq" || graphType === "histogram") {
                  bracketSource = null;
                } else if (graphType === "effect-size" && rankBasedSource) {
                  bracketSource = null;
                } else if (
                  graphType === "rank-interval" &&
                  draft.bracketSource?.analysis !== "dunn-posthoc"
                ) {
                  bracketSource = null;
                }
                setDraft({ ...draft, graphType, bracketSource });
              }}
            >
              <option value="dot">Dot plot</option>
              <option value="bar">Bar chart with error bars</option>
              <option value="box">Box-and-whisker</option>
              <option value="violin">Violin</option>
              <option value="qq">QQ plot</option>
              <option value="histogram">Frequency histogram</option>
              <option value="effect-size">Effect-size intervals (Hedges&apos; g)</option>
              <option value="rank-interval">Mean-rank difference intervals</option>
            </select>
          </div>
          {draft.graphType !== "effect-size" && draft.graphType !== "rank-interval" && (
            <>
          <div>
            <label htmlFor="graph-bar-statistic">Bar statistic</label>
            <select
              id="graph-bar-statistic"
              value={draft.barStatistic}
              onChange={(event) => {
                const value = event.target.value as BarStatistic;
                setDraft({
                  ...draft,
                  barStatistic: value,
                  errorBar: value === "median" ? "none" : draft.errorBar,
                });
              }}
            >
              <option value="mean">Mean</option>
              <option value="median">Median</option>
            </select>
          </div>
          <div>
            <label htmlFor="graph-error-bar">Error bars</label>
            <select
              id="graph-error-bar"
              value={draft.errorBar}
              disabled={draft.barStatistic === "median"}
              onChange={(event) =>
                setDraft({
                  ...draft,
                  errorBar: event.target.value as ErrorBarType,
                })
              }
            >
              <option value="none">None</option>
              <option value="sd">SD</option>
              <option value="sem">SEM</option>
              <option value="ci">Confidence interval</option>
            </select>
          </div>
          <div>
            <label htmlFor="graph-confidence">Confidence level (%)</label>
            <input
              id="graph-confidence"
              type="number"
              min="0.01"
              max="99.99"
              step="any"
              value={draft.confidencePercent}
              onChange={(event) =>
                setDraft({ ...draft, confidencePercent: event.target.value })
              }
            />
          </div>
          <div>
            <label htmlFor="graph-frequency-bins">Frequency bins</label>
            <input
              id="graph-frequency-bins"
              type="number"
              min="1"
              max="200"
              step="1"
              value={draft.frequencyBins}
              onChange={(event) =>
                setDraft({ ...draft, frequencyBins: event.target.value })
              }
            />
          </div>
          <div>
            <label htmlFor="graph-labels" className="inline-check">
              <input
                id="graph-labels"
                type="checkbox"
                checked={draft.showLabels}
                onChange={(event) =>
                  setDraft({ ...draft, showLabels: event.target.checked })
                }
              />
              Show bar labels
            </label>
          </div>
            </>
          )}
        </div>
        <GraphStyleControls
          idPrefix="column-graph"
          draft={styleDraft}
          onChange={setStyleDraft}
          onReset={() => setStyleDraft(styleToDraft(DEFAULT_COLUMN_STYLE))}
          showPointControls={
            draft.graphType === "dot" ||
            draft.graphType === "box" ||
            draft.graphType === "qq" ||
            draft.graphType === "effect-size" ||
            draft.graphType === "rank-interval"
          }
        />
        {(draft.graphType === "dot" ||
          draft.graphType === "bar" ||
          draft.graphType === "box" ||
          draft.graphType === "violin" ||
          draft.graphType === "effect-size" ||
          draft.graphType === "rank-interval") && (
          <SignificanceBracketControls
            idPrefix="column-graph"
            source={draft.bracketSource}
            brackets={data?.brackets ?? []}
            supportsNemenyi={false}
            groupTitles={(data?.columns ?? []).map((column) => column.title)}
            forEffectSize={draft.graphType === "effect-size"}
            forRankInterval={draft.graphType === "rank-interval"}
            onChange={(bracketSource) => setDraft({ ...draft, bracketSource })}
          />
        )}
        <div className="graph-form-actions">
          <button type="submit" disabled={savingSettings}>
            {savingSettings ? "Saving settings…" : "Update graph"}
          </button>
        </div>
      </form>)}

      {formError && <p className="error">{formError}</p>}
      {settingsError && <p className="error">{settingsError}</p>}
      {resultQuery.isError && <p className="error">{errorMessage(resultQuery.error)}</p>}
      {resultQuery.isLoading && <p>Generating graph…</p>}

      {data && (
        <div className="graph-results">
          <p className="muted">
            {data.params.graph_type === "effect-size"
              ? `Options used: effect-size interval plot (Hedges' g), confidence level ${formatPercent(data.params.bracket_source?.params.confidence_level ?? data.params.confidence_level)}.`
              : data.params.graph_type === "rank-interval"
                ? rankIntervalSummary(
                    data.params.bracket_source,
                    data.params.bracket_source?.params.confidence_level ?? data.params.confidence_level,
                  )
                : `Options used: ${graphTypeLabel(data.params.graph_type)}, bar statistic ${data.params.bar_statistic}, error bars ${errorBarLabel(data.params.error_bar)}, confidence level ${formatPercent(data.params.confidence_level)}, frequency bins ${data.params.frequency_bins}, labels ${data.params.show_labels ? "on" : "off"}, significance brackets ${data.brackets.length}.`}
          </p>
          <PlotlyChart figure={data.figure} />
          <GraphExportControls
            tableId={tableId}
            onExport={(params) => exportColumnGraph(tableId, data.params, params)}
          />
          {notes.length > 0 && (
            <ul className="descriptive-notes">
              {notes.map((note, index) => (
                <li key={index}>{note}</li>
              ))}
            </ul>
          )}
        </div>
      )}
    </section>
  );
}
