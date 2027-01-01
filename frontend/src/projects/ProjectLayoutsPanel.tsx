import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import LayoutGraphPanel from "./LayoutGraphPanel";
import { useState, type FormEvent } from "react";

import { downloadFile } from "../tables/exportParams";

import {
  ApiError,
  createLayout,
  deleteLayout,
  listLayouts,
  listTables,
  exportLayout,
  updateLayout,
  type ProjectLayout,
  type LayoutPanel,
  type LayoutSpec,
} from "../api/client";

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "Something went wrong. Please try again.";
}

export default function ProjectLayoutsPanel({ projectId }: { projectId: number }) {
  const queryClient = useQueryClient();
  const queryKey = ["layouts", projectId];
  const layoutsQuery = useQuery({ queryKey, queryFn: () => listLayouts(projectId) });
  const tablesQuery = useQuery({ queryKey: ["tables", projectId], queryFn: () => listTables(projectId) });

  const tableRevision = (tableId: number): number => {
    const table = tablesQuery.data?.find((t) => t.id === tableId);
    return table ? new Date(table.updated_at).getTime() : 0;
  };

  const [name, setName] = useState("");
  const [rows, setRows] = useState(2);
  const [columns, setColumns] = useState(2);
  const [formError, setFormError] = useState<string | null>(null);

  const createMutation = useMutation({
    mutationFn: (payload: { name: string; spec: LayoutSpec }) =>
      createLayout(projectId, payload),
    onSuccess: async () => {
      setName("");
      setFormError(null);
      await queryClient.invalidateQueries({ queryKey });
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (id: number) => deleteLayout(id),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey });
    },
  });

  const onSubmit = (event: FormEvent) => {
    event.preventDefault();
    const cleaned = name.trim();
    if (cleaned === "") {
      setFormError("Enter a name for the layout.");
      return;
    }
    if (rows < 1 || rows > 6 || columns < 1 || columns > 6) {
      setFormError("Rows and columns must be between 1 and 6.");
      return;
    }
    setFormError(null);
    createMutation.mutate({ name: cleaned, spec: { rows, columns, panels: [] } });
  };

  const addPanel = async (layout: ProjectLayout, panel: LayoutPanel) => {
    const nextSpec: LayoutSpec = {
      ...layout.spec,
      panels: [...layout.spec.panels, panel],
    };
    await updateLayout(layout.id, { spec: nextSpec });
    await queryClient.invalidateQueries({ queryKey });
  };

  return (
    <div className="card stack">
      <h2>Layouts (multi-graph figures)</h2>
      <p className="muted">
        Arrange graphs from this project into a multi-panel figure. Panels reference a
        table and a graph family.
      </p>
      {layoutsQuery.isLoading && <p className="muted">Loading layouts…</p>}
      {layoutsQuery.isError && <p className="error">{errorMessage(layoutsQuery.error)}</p>}
      {layoutsQuery.data?.length === 0 && <p className="muted">No layouts yet.</p>}
      {layoutsQuery.data?.map((layout) => (
        <div className="stack" key={layout.id} style={{ border: "1px solid #ddd", padding: "0.5rem" }}>
          <div className="row">
            <strong>{layout.name}</strong>
            <button
              type="button"
              className="secondary"
              disabled={deleteMutation.isPending}
              onClick={() => {
                if (window.confirm(`Delete layout "${layout.name}"?`)) {
                  deleteMutation.mutate(layout.id);
                }
              }}
            >
              Delete
            </button>
            <button
              type="button"
              className="secondary"
              onClick={async () => {
                try {
                  const file = await exportLayout(layout.id, {
                    format: "png",
                    width_inches: 8,
                    height_inches: 5,
                    dpi: 300,
                  });
                  downloadFile(file);
                } catch (error) {
                  setFormError(errorMessage(error));
                }
              }}
            >
              Export
            </button>
          </div>
          <div
            className="layout-grid"
            style={{
              display: "grid",
              gridTemplateColumns: `repeat(${layout.spec.columns}, 1fr)`,
              gridTemplateRows: `repeat(${layout.spec.rows}, 120px)`,
              gap: "0.5rem",
            }}
          >
            {layout.spec.panels.map((panel, index) => (
              <div
                key={index}
                style={{
                  gridRow: `${panel.row + 1} / span ${panel.rowspan}`,
                  gridColumn: `${panel.col + 1} / span ${panel.colspan}`,
                  border: "1px dashed #999",
                  padding: "0.25rem",
                  overflow: "hidden",
                }}
              >
                <LayoutGraphPanel tableId={panel.table_id} family={panel.graph_family} projectId={projectId} revision={tableRevision(panel.table_id)} />
              </div>
            ))}
          </div>
          <details>
            <summary>Add panel</summary>
            <AddPanelForm
              tables={tablesQuery.data ?? []}
              onAdd={(panel) => addPanel(layout, panel)}
            />
          </details>
        </div>
      ))}
      {deleteMutation.isError && <p className="error">{errorMessage(deleteMutation.error)}</p>}

      <form className="stack" onSubmit={onSubmit}>
        <h3>New layout</h3>
        <div className="table-form-row">
          <div>
            <label htmlFor="layout-name">Name</label>
            <input
              id="layout-name"
              value={name}
              onChange={(e) => setName(e.target.value)}
              maxLength={200}
              required
            />
          </div>
          <div>
            <label htmlFor="layout-rows">Rows</label>
            <input
              id="layout-rows"
              type="number"
              min={1}
              max={6}
              value={rows}
              onChange={(e) => setRows(Number(e.target.value))}
            />
          </div>
          <div>
            <label htmlFor="layout-columns">Columns</label>
            <input
              id="layout-columns"
              type="number"
              min={1}
              max={6}
              value={columns}
              onChange={(e) => setColumns(Number(e.target.value))}
            />
          </div>
        </div>
        {formError && <p className="error">{formError}</p>}
        {createMutation.isError && <p className="error">{errorMessage(createMutation.error)}</p>}
        <button type="submit" disabled={createMutation.isPending}>
          {createMutation.isPending ? "Creating…" : "Create layout"}
        </button>
      </form>
    </div>
  );
}

function AddPanelForm({
  tables,
  onAdd,
}: {
  tables: { id: number; name: string; kind: string }[];
  onAdd: (panel: LayoutPanel) => Promise<void>;
}) {
  const [tableId, setTableId] = useState<number | null>(null);
  const [family, setFamily] = useState("column");
  const [row, setRow] = useState(0);
  const [col, setCol] = useState(0);
  const [rowspan, setRowspan] = useState(1);
  const [colspan, setColspan] = useState(1);
  const [error, setError] = useState<string | null>(null);

  const families = [
    "column",
    "xy",
    "grouped",
    "volcano",
    "pie",
    "roc",
    "bland-altman",
    "bubble",
    "n-way-anova-means",
    "survival",
    "contingency",
  ];

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (tableId === null) return;
    setError(null);
    try {
      await onAdd({ row, col, rowspan, colspan, table_id: tableId, graph_family: family });
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  return (
    <form className="stack" onSubmit={submit}>
      <div className="table-form-row">
        <div>
          <label>Table</label>
          <select value={tableId ?? ""} onChange={(e) => setTableId(Number(e.target.value))}>
            <option value="">Select…</option>
            {tables.map((t) => (
              <option key={t.id} value={t.id}>
                {t.name} ({t.kind})
              </option>
            ))}
          </select>
        </div>
        <div>
          <label>Graph family</label>
          <select value={family} onChange={(e) => setFamily(e.target.value)}>
            {families.map((f) => (
              <option key={f} value={f}>
                {f}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label>Row</label>
          <input type="number" min={0} value={row} onChange={(e) => setRow(Number(e.target.value))} />
        </div>
        <div>
          <label>Col</label>
          <input type="number" min={0} value={col} onChange={(e) => setCol(Number(e.target.value))} />
        </div>
        <div>
          <label>Rowspan</label>
          <input type="number" min={1} max={6} value={rowspan} onChange={(e) => setRowspan(Number(e.target.value))} />
        </div>
        <div>
          <label>Colspan</label>
          <input type="number" min={1} max={6} value={colspan} onChange={(e) => setColspan(Number(e.target.value))} />
        </div>
      </div>
      <button type="submit" disabled={tableId === null}>
        Add panel
      </button>
      {error && <p className="error">{error}</p>}
    </form>
  );
}
