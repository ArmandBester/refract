import { useQuery } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";

import { ApiError, getTable } from "../api/client";
import TableEditor from "./TableEditor";

const KIND_LABELS = {
  column: "Column",
  xy: "XY",
  grouped: "Grouped",
} as const;

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "Something went wrong. Please try again.";
}

export default function TablePage() {
  const { id = "" } = useParams();
  const tableQuery = useQuery({
    queryKey: ["tables", id],
    queryFn: () => getTable(id),
  });

  if (tableQuery.isLoading) return <p>Loading table…</p>;
  if (tableQuery.isError) {
    return (
      <div className="stack">
        <p className="error">{errorMessage(tableQuery.error)}</p>
        <Link to="/">Back to projects</Link>
      </div>
    );
  }

  const table = tableQuery.data!;

  return (
    <div className="stack">
      <p>
        <Link to={`/projects/${table.project_id}`}>← Back to project</Link>
      </p>
      <div>
        <h1>{table.name}</h1>
        <p className="muted">
          {KIND_LABELS[table.kind]} table · {table.rows.length} rows × {table.columns.length}{" "}
          columns
        </p>
      </div>
      <TableEditor key={table.id} initialTable={table} />
    </div>
  );
}
