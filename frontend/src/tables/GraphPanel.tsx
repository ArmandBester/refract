import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  computeColumnGraph,
  exportColumnGraph,
  type BarStatistic,
  type ColumnGraphParams,
  type ColumnGraphType,
  type ErrorBarType,
} from "../api/client";
import {
  collectGraphNotes,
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

const DEFAULT_PARAMS: ColumnGraphParams = {
  graph_type: "dot",
  bar_statistic: "mean",
  error_bar: "sd",
  confidence_level: 0.95,
  show_labels: true,
  style: DEFAULT_COLUMN_STYLE,
};

interface DraftParams {
  graphType: ColumnGraphType;
  barStatistic: BarStatistic;
  errorBar: ErrorBarType;
  confidencePercent: string;
  showLabels: boolean;
}

function graphTypeLabel(graphType: ColumnGraphType): string {
  if (graphType === "dot") return "dot plot";
  if (graphType === "bar") return "bar chart";
  if (graphType === "box") return "box-and-whisker plot";
  return "violin plot";
}

export default function GraphPanel({
  tableId,
  revision,
}: {
  tableId: number;
  revision: number;
}) {
  const [draft, setDraft] = useState<DraftParams>({
    graphType: "dot",
    barStatistic: "mean",
    errorBar: "sd",
    confidencePercent: "95",
    showLabels: true,
  });
  const [applied, setApplied] = useState<ColumnGraphParams>(DEFAULT_PARAMS);
  const [styleDraft, setStyleDraft] = useState<GraphStyleDraft>(() =>
    styleToDraft(DEFAULT_COLUMN_STYLE),
  );
  const [formError, setFormError] = useState<string | null>(null);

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
    const parsedStyle = parseGraphStyleDraft(styleDraft);
    if (parsedStyle.error !== null) {
      setFormError(parsedStyle.error);
      return;
    }
    setFormError(null);
    setApplied({
      graph_type: draft.graphType,
      bar_statistic: draft.barStatistic,
      error_bar: draft.errorBar,
      confidence_level: confidencePercent / 100,
      show_labels: draft.showLabels,
      style: parsedStyle.style,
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

      <form onSubmit={applyParams}>
        <div className="table-form-row descriptive-controls">
          <div>
            <label htmlFor="graph-type">Graph type</label>
            <select
              id="graph-type"
              value={draft.graphType}
              onChange={(event) =>
                setDraft({
                  ...draft,
                  graphType: event.target.value as ColumnGraphType,
                })
              }
            >
              <option value="dot">Dot plot</option>
              <option value="bar">Bar chart with error bars</option>
              <option value="box">Box-and-whisker</option>
              <option value="violin">Violin</option>
            </select>
          </div>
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
        </div>
        <GraphStyleControls
          idPrefix="column-graph"
          draft={styleDraft}
          onChange={setStyleDraft}
          onReset={() => setStyleDraft(styleToDraft(DEFAULT_COLUMN_STYLE))}
          showPointControls={
            draft.graphType === "dot" || draft.graphType === "box"
          }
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
            Options used: {graphTypeLabel(data.params.graph_type)}, bar statistic{" "}
            {data.params.bar_statistic}, error bars{" "}
            {errorBarLabel(data.params.error_bar)}, confidence level{" "}
            {formatPercent(data.params.confidence_level)}, labels{" "}
            {data.params.show_labels ? "on" : "off"}.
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
