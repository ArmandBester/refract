import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  computeXyGraph,
  type XyGraphParams,
  type XyGraphType,
} from "../api/client";
import {
  collectGraphNotes,
  DEFAULT_XY_STYLE,
  errorMessage,
} from "./graphDefaults";
import PlotlyChart from "./PlotlyChart";

const DEFAULT_PARAMS: XyGraphParams = {
  graph_type: "scatter",
  style: DEFAULT_XY_STYLE,
};

function graphTypeLabel(graphType: XyGraphType): string {
  return graphType === "line" ? "line graph" : "scatter plot";
}

export default function XyGraphPanel({
  tableId,
  revision,
}: {
  tableId: number;
  revision: number;
}) {
  const [graphType, setGraphType] = useState<XyGraphType>("scatter");
  const [applied, setApplied] = useState<XyGraphParams>(DEFAULT_PARAMS);

  const resultQuery = useQuery({
    queryKey: ["xy-graph", tableId, revision, applied],
    queryFn: () => computeXyGraph(tableId, applied),
  });

  const applyParams = (event: FormEvent) => {
    event.preventDefault();
    setApplied({
      graph_type: graphType,
      style: { ...DEFAULT_XY_STYLE },
    });
  };

  const data = resultQuery.data;
  const notes = data ? collectGraphNotes(data.notes, data.series) : [];

  return (
    <section className="card graph-panel">
      <div className="row">
        <div>
          <h2>XY graph</h2>
          <p className="muted">
            Built on the server from the saved table as a Plotly figure. Points keep
            table row order; rows with missing or non-numeric X or Y are skipped, and
            line graphs break at those rows.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Updating graph…</span>}
      </div>

      <form className="table-form-row descriptive-controls" onSubmit={applyParams}>
        <div>
          <label htmlFor="xy-graph-type">Graph type</label>
          <select
            id="xy-graph-type"
            value={graphType}
            onChange={(event) => setGraphType(event.target.value as XyGraphType)}
          >
            <option value="scatter">Scatter plot</option>
            <option value="line">Line graph</option>
          </select>
        </div>
        <button type="submit">Update graph</button>
      </form>

      {resultQuery.isError && <p className="error">{errorMessage(resultQuery.error)}</p>}
      {resultQuery.isLoading && <p>Generating graph…</p>}

      {data && (
        <div className="graph-results">
          <p className="muted">
            Options used: {graphTypeLabel(data.params.graph_type)} for X column{" "}
            {data.x_column_title}; row order preserved.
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
