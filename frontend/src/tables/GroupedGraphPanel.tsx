import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  computeGroupedGraph,
  exportGroupedGraph,
  type BarStatistic,
  type ErrorBarType,
  type GroupedGraphParams,
} from "../api/client";
import {
  collectGraphNotes,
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

const DEFAULT_PARAMS: GroupedGraphParams = {
  graph_type: "bar",
  bar_statistic: "mean",
  error_bar: "sd",
  confidence_level: 0.95,
  show_labels: true,
  style: DEFAULT_GROUPED_STYLE,
};

interface DraftParams {
  barStatistic: BarStatistic;
  errorBar: ErrorBarType;
  confidencePercent: string;
  showLabels: boolean;
}

export default function GroupedGraphPanel({
  tableId,
  revision,
}: {
  tableId: number;
  revision: number;
}) {
  const [draft, setDraft] = useState<DraftParams>({
    barStatistic: "mean",
    errorBar: "sd",
    confidencePercent: "95",
    showLabels: true,
  });
  const [applied, setApplied] = useState<GroupedGraphParams>(DEFAULT_PARAMS);
  const [styleDraft, setStyleDraft] = useState<GraphStyleDraft>(() =>
    styleToDraft(DEFAULT_GROUPED_STYLE),
  );
  const [formError, setFormError] = useState<string | null>(null);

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
    setFormError(null);
    setApplied({
      graph_type: "bar",
      bar_statistic: draft.barStatistic,
      error_bar: draft.errorBar,
      confidence_level: confidencePercent / 100,
      show_labels: draft.showLabels,
      style: parsedStyle.style,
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

      <form onSubmit={applyParams}>
        <div className="table-form-row descriptive-controls">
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
        </div>
        <GraphStyleControls
          idPrefix="grouped-graph"
          draft={styleDraft}
          onChange={setStyleDraft}
          onReset={() => setStyleDraft(styleToDraft(DEFAULT_GROUPED_STYLE))}
          showPointControls={false}
        />
        <div className="graph-form-actions">
          <button type="submit">Update graph</button>
        </div>
      </form>

      {formError && <p className="error">{formError}</p>}
      {resultQuery.isError && <p className="error">{errorMessage(resultQuery.error)}</p>}
      {resultQuery.isLoading && <p>Generating graph…</p>}

      {data && (
        <div className="graph-results">
          <p className="muted">
            Options used: grouped bar chart, bar statistic {data.params.bar_statistic},
            error bars {errorBarLabel(data.params.error_bar)}, confidence level{" "}
            {formatPercent(data.params.confidence_level)}, labels{" "}
            {data.params.show_labels ? "on" : "off"}.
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
