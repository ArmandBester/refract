import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  computeXyGraph,
  exportXyGraph,
  getXyGraphSettings,
  saveXyGraphSettings,
  type XyGraphParams,
  type XyGraphType,
} from "../api/client";
import {
  collectGraphNotes,
  DEFAULT_XY_STYLE,
  errorMessage,
  type GraphStyleDraft,
  parseXyGraphStyleDraft,
  styleToDraft,
} from "./graphDefaults";
import GraphExportControls from "./GraphExportControls";
import GraphStyleControls from "./GraphStyleControls";
import PlotlyChart from "./PlotlyChart";

const DEFAULT_PARAMS: XyGraphParams = {
  graph_type: "scatter",
  style: DEFAULT_XY_STYLE,
};

const SETTINGS_FALLBACK = "Saved graph settings could not be loaded; using defaults.";
const SETTINGS_SAVE_FALLBACK = "The graph settings could not be saved.";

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
  const settingsQuery = useQuery({
    queryKey: ["xy-graph-settings", tableId],
    queryFn: () => getXyGraphSettings(tableId),
  });

  if (settingsQuery.isPending) {
    return (
      <section className="card graph-panel">
        <h2>XY graph</h2>
        <p className="muted">Loading graph settings…</p>
      </section>
    );
  }

  return (
    <XyGraphPanelContent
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

function XyGraphPanelContent({
  tableId,
  revision,
  initialParams,
  settingsLoadError,
}: {
  tableId: number;
  revision: number;
  initialParams: XyGraphParams;
  settingsLoadError: string | null;
}) {
  const queryClient = useQueryClient();
  const [graphType, setGraphType] = useState<XyGraphType>(
    initialParams.graph_type,
  );
  const [applied, setApplied] = useState<XyGraphParams>(initialParams);
  const [styleDraft, setStyleDraft] = useState<GraphStyleDraft>(() =>
    styleToDraft(initialParams.style),
  );
  const [formError, setFormError] = useState<string | null>(null);
  const [settingsError, setSettingsError] = useState<string | null>(null);
  const [savingSettings, setSavingSettings] = useState(false);

  const resultQuery = useQuery({
    queryKey: ["xy-graph", tableId, revision, applied],
    queryFn: () => computeXyGraph(tableId, applied),
  });

  const applyParams = (event: FormEvent) => {
    event.preventDefault();
    const parsedStyle = parseXyGraphStyleDraft(styleDraft);
    if (parsedStyle.error !== null) {
      setFormError(parsedStyle.error);
      return;
    }
    const nextParams: XyGraphParams = {
      graph_type: graphType,
      style: parsedStyle.style,
    };
    setFormError(null);
    setSettingsError(null);
    setApplied(nextParams);
    setSavingSettings(true);
    void saveXyGraphSettings(tableId, nextParams)
      .then((saved) => {
        queryClient.setQueryData(["xy-graph-settings", tableId], saved);
      })
      .catch((error) => {
        setSettingsError(errorMessage(error, SETTINGS_SAVE_FALLBACK));
      })
      .finally(() => {
        setSavingSettings(false);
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

      {settingsLoadError && <p className="error">{settingsLoadError}</p>}

      <form onSubmit={applyParams}>
        <div className="table-form-row descriptive-controls">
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
        </div>
        <GraphStyleControls
          idPrefix="xy-graph"
          draft={styleDraft}
          onChange={setStyleDraft}
          onReset={() => setStyleDraft(styleToDraft(DEFAULT_XY_STYLE))}
          showPointControls
          showLineWidth
        />
        <div className="graph-form-actions">
          <button type="submit" disabled={savingSettings}>
            {savingSettings ? "Saving settings…" : "Update graph"}
          </button>
        </div>
      </form>

      {formError && <p className="error">{formError}</p>}
      {settingsError && <p className="error">{settingsError}</p>}
      {resultQuery.isError && <p className="error">{errorMessage(resultQuery.error)}</p>}
      {resultQuery.isLoading && <p>Generating graph…</p>}

      {data && (
        <div className="graph-results">
          <p className="muted">
            Options used: {graphTypeLabel(data.params.graph_type)} for X column{" "}
            {data.x_column_title}; row order preserved.
          </p>
          <PlotlyChart figure={data.figure} />
          <GraphExportControls
            tableId={tableId}
            onExport={(params) => exportXyGraph(tableId, data.params, params)}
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
