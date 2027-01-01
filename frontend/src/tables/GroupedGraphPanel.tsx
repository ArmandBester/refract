import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  computeGroupedGraph,
  exportGroupedGraph,
  getGroupedGraphSettings,
  saveGroupedGraphSettings,
  type BarStatistic,
  type ErrorBarType,
  type GroupedGraphParams,
  type GroupedGraphType,
  type PosthocBracketSource,
} from "../api/client";
import {
  collectGraphNotes,
  confidencePercentDraft,
  DEFAULT_GROUPED_STYLE,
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

const DEFAULT_PARAMS: GroupedGraphParams = {
  graph_type: "bar",
  bar_statistic: "mean",
  error_bar: "sd",
  confidence_level: 0.95,
  show_labels: true,
  significance_brackets: [],
  bracket_source: null,
  style: DEFAULT_GROUPED_STYLE,
};

const SETTINGS_FALLBACK = "Saved graph settings could not be loaded; using defaults.";
const SETTINGS_SAVE_FALLBACK = "The graph settings could not be saved.";

interface DraftParams {
  graphType: GroupedGraphType;
  barStatistic: BarStatistic;
  errorBar: ErrorBarType;
  confidencePercent: string;
  showLabels: boolean;
  bracketSource: PosthocBracketSource | null;
}

function draftFromParams(params: GroupedGraphParams): DraftParams {
  return {
    graphType: params.graph_type,
    barStatistic: params.bar_statistic,
    errorBar: params.error_bar,
    confidencePercent: confidencePercentDraft(params.confidence_level),
    showLabels: params.show_labels,
    bracketSource: params.bracket_source ?? null,
  };
}

export default function GroupedGraphPanel({
  tableId,
  revision,
  readOnly,
}: {
  tableId: number;
  revision: number;
  readOnly?: boolean;
}) {
  const settingsQuery = useQuery({
    queryKey: ["grouped-graph-settings", tableId],
    queryFn: () => getGroupedGraphSettings(tableId),
  });

  if (settingsQuery.isPending) {
    return (
      <section className="card graph-panel">
        <h2>Grouped graph</h2>
        <p className="muted">Loading graph settings…</p>
      </section>
    );
  }

  return (
    <GroupedGraphPanelContent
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

function GroupedGraphPanelContent({
  tableId,
  revision,
  readOnly,
  initialParams,
  settingsLoadError,
}: {
  tableId: number;
  revision: number;
  readOnly?: boolean;
  initialParams: GroupedGraphParams;
  settingsLoadError: string | null;
}) {
  const queryClient = useQueryClient();
  const [draft, setDraft] = useState<DraftParams>(() =>
    draftFromParams(initialParams),
  );
  const [applied, setApplied] = useState<GroupedGraphParams>(initialParams);
  const [styleDraft, setStyleDraft] = useState<GraphStyleDraft>(() =>
    styleToDraft(initialParams.style),
  );
  const [formError, setFormError] = useState<string | null>(null);
  const [settingsError, setSettingsError] = useState<string | null>(null);
  const [savingSettings, setSavingSettings] = useState(false);

  const resultQuery = useQuery({
    queryKey: ["grouped-graph", tableId, revision, applied],
    queryFn: () => computeGroupedGraph(tableId, applied),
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
    const parsedStyle = parseGraphStyleDraft(styleDraft);
    if (parsedStyle.error !== null) {
      setFormError(parsedStyle.error);
      return;
    }
    const nextParams: GroupedGraphParams = {
      graph_type: draft.graphType,
      bar_statistic: draft.barStatistic,
      error_bar: draft.errorBar,
      confidence_level: confidencePercent / 100,
      show_labels: draft.showLabels,
      significance_brackets: [],
      bracket_source: draft.bracketSource,
      style: parsedStyle.style,
    };
    setFormError(null);
    setSettingsError(null);
    setApplied(nextParams);
    setSavingSettings(true);
    void saveGroupedGraphSettings(tableId, nextParams)
      .then((saved) => {
        queryClient.setQueryData(["grouped-graph-settings", tableId], saved);
      })
      .catch((error) => {
        setSettingsError(errorMessage(error, SETTINGS_SAVE_FALLBACK));
      })
      .finally(() => {
        setSavingSettings(false);
      });
  };

  const data = resultQuery.data;
  const notes = data ? collectGraphNotes(data.notes, data.groups) : [];

  return (
    <section className="card graph-panel">
      <div className="row">
        <div>
          <h2>Grouped graph</h2>
          <p className="muted">
            Built on the server from the saved table as a Plotly figure. Columns with the
            same Group header are pooled as replicates; column titles label ungrouped
            columns.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Updating graph…</span>}
      </div>

      {settingsLoadError && <p className="error">{settingsLoadError}</p>}

      {!readOnly && (<form onSubmit={applyParams}>
        <div className="table-form-row descriptive-controls">
          <div>
            <label htmlFor="grouped-graph-type">Graph type</label>
            <select
              id="grouped-graph-type"
              value={draft.graphType}
              onChange={(event) => {
                const graphType = event.target.value as GroupedGraphType;
                const rankBasedSource = isRankPosthoc(draft.bracketSource?.analysis);
                let bracketSource = draft.bracketSource;
                if (graphType === "effect-size" && rankBasedSource) {
                  bracketSource = null;
                } else if (graphType === "rank-interval" && !rankBasedSource) {
                  bracketSource = null;
                }
                setDraft({ ...draft, graphType, bracketSource });
              }}
            >
              <option value="bar">Bar chart with error bars</option>
              <option value="effect-size">Effect-size intervals (Hedges&apos; g)</option>
              <option value="rank-interval">Mean-rank difference intervals</option>
            </select>
          </div>
          {draft.graphType !== "effect-size" && draft.graphType !== "rank-interval" && (
            <>
          <div>
            <label htmlFor="grouped-bar-statistic">Bar statistic</label>
            <select
              id="grouped-bar-statistic"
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
            <label htmlFor="grouped-error-bar">Error bars</label>
            <select
              id="grouped-error-bar"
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
            <label htmlFor="grouped-confidence">Confidence level (%)</label>
            <input
              id="grouped-confidence"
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
            <label htmlFor="grouped-labels" className="inline-check">
              <input
                id="grouped-labels"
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
          idPrefix="grouped-graph"
          draft={styleDraft}
          onChange={setStyleDraft}
          onReset={() => setStyleDraft(styleToDraft(DEFAULT_GROUPED_STYLE))}
          showPointControls={
            draft.graphType === "effect-size" || draft.graphType === "rank-interval"
          }
        />
        <SignificanceBracketControls
          idPrefix="grouped-graph"
          source={draft.bracketSource}
          brackets={data?.brackets ?? []}
          supportsNemenyi
          groupTitles={(data?.groups ?? []).map((group) => group.title)}
          forEffectSize={draft.graphType === "effect-size"}
          forRankInterval={draft.graphType === "rank-interval"}
          onChange={(bracketSource) => setDraft({ ...draft, bracketSource })}
        />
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
                : `Options used: grouped bar chart, bar statistic ${data.params.bar_statistic}, error bars ${errorBarLabel(data.params.error_bar)}, confidence level ${formatPercent(data.params.confidence_level)}, labels ${data.params.show_labels ? "on" : "off"}, significance brackets ${data.brackets.length}.`}
          </p>
          <PlotlyChart figure={data.figure} />
          <GraphExportControls
            tableId={tableId}
            onExport={(params) => exportGroupedGraph(tableId, data.params, params)}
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
