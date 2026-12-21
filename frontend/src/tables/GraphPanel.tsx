import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  ApiError,
  computeColumnGraph,
  type BarStatistic,
  type ColumnGraphParams,
  type ColumnGraphType,
  type ErrorBarType,
  type GraphStyle,
} from "../api/client";
import PlotlyChart from "./PlotlyChart";

const DEFAULT_STYLE: GraphStyle = {
  color: "#2f6f9f",
  background_color: "#ffffff",
  font_family: 'system-ui, -apple-system, "Segoe UI", sans-serif',
  font_size: 14,
  title: "",
  x_axis_title: "Columns",
  y_axis_title: "Value",
  point_shape: "circle",
  point_size: 9,
};

const DEFAULT_PARAMS: ColumnGraphParams = {
  graph_type: "dot",
  bar_statistic: "mean",
  error_bar: "sd",
  confidence_level: 0.95,
  show_labels: true,
  style: DEFAULT_STYLE,
};

interface DraftParams {
  graphType: ColumnGraphType;
  barStatistic: BarStatistic;
  errorBar: ErrorBarType;
  confidencePercent: string;
  showLabels: boolean;
}

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "The graph could not be generated.";
}

function formatPercent(value: number): string {
  return `${Number((value * 100).toPrecision(6))}%`;
}

function graphTypeLabel(graphType: ColumnGraphType): string {
  if (graphType === "dot") return "dot plot";
  if (graphType === "bar") return "bar chart";
  if (graphType === "box") return "box-and-whisker plot";
  return "violin plot";
}

function errorBarLabel(errorBar: ErrorBarType): string {
  if (errorBar === "none") return "none";
  if (errorBar === "sd") return "SD";
  if (errorBar === "sem") return "SEM";
  return "confidence interval";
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
    setFormError(null);
    setApplied({
      graph_type: draft.graphType,
      bar_statistic: draft.barStatistic,
      error_bar: draft.errorBar,
      confidence_level: confidencePercent / 100,
      show_labels: draft.showLabels,
      style: { ...DEFAULT_STYLE },
    });
  };

  const data = resultQuery.data;
  const notes = data
    ? Array.from(
        new Set([
          ...data.notes,
          ...data.columns
            .filter((column) => !column.available)
            .map((column) => `${column.title}: ${column.note ?? "Not available"}`),
          ...data.columns.flatMap((column) =>
            column.notes.map((note) => `${column.title}: ${note}`),
          ),
        ]),
      )
    : [];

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

      <form className="table-form-row descriptive-controls" onSubmit={applyParams}>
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
        <button type="submit">Update graph</button>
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
