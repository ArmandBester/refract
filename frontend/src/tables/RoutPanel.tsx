import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  ApiError,
  computeRout,
  type AssumptionCheck,
  type RoutColumnResult,
  type RoutParams,
  type RoutPoint,
} from "../api/client";

const DEFAULT_PARAMS: RoutParams = { q: 0.01 };

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "ROUT outlier detection could not be computed.";
}

function formatNumber(value: number | null | undefined, digits = 6): string {
  if (value === null || value === undefined) return "—";
  if (!Number.isFinite(value)) return String(value);
  return Number(value.toPrecision(digits)).toString();
}

function formatP(value: number | null | undefined): string {
  if (value === null || value === undefined) return "—";
  if (value !== 0 && Math.abs(value) < 0.0001) return value.toExponential(3);
  return formatNumber(value, 4);
}

function checkStatusLabel(status: AssumptionCheck["status"]): string {
  return status === "not_applicable" ? "not applicable" : status;
}

function PointTable({ points }: { points: RoutPoint[] }) {
  const [open, setOpen] = useState(false);
  if (points.length === 0) return null;
  const inspected = points.filter((point) => point.tested || point.is_outlier);
  if (inspected.length === 0) return null;
  return (
    <details
      className="frequency-details"
      onToggle={(event) => setOpen(event.currentTarget.open)}
    >
      <summary>
        Tested and flagged points ({inspected.length} of {points.length})
      </summary>
      {open && (
        <div className="table-scroll qq-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th scope="col">Row</th>
                <th scope="col">Value</th>
                <th scope="col">Residual</th>
                <th scope="col">|residual| / RSDR</th>
                <th scope="col">P value</th>
                <th scope="col">BH threshold</th>
                <th scope="col">Flagged</th>
              </tr>
            </thead>
            <tbody>
              {inspected.map((point) => (
                <tr key={point.row_index}>
                  <td>{point.row_index + 1}</td>
                  <td>
                    {point.is_outlier ? (
                      <strong>{formatNumber(point.value)}</strong>
                    ) : (
                      formatNumber(point.value)
                    )}
                  </td>
                  <td>{formatNumber(point.residual)}</td>
                  <td>{formatNumber(point.t_ratio)}</td>
                  <td>{formatP(point.p_value)}</td>
                  <td>{formatNumber(point.threshold)}</td>
                  <td>
                    {point.is_outlier
                      ? "outlier"
                      : point.tested
                        ? "tested"
                        : "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </details>
  );
}

function ColumnResult({ column }: { column: RoutColumnResult }) {
  if (!column.available) {
    return (
      <section className="descriptive-column">
        <div className="row descriptive-column-header">
          <h3>{column.title}</h3>
          <span className="muted">
            n = {column.n} · missing = {column.missing} · non-numeric ={" "}
            {column.non_numeric}
          </span>
        </div>
        <p className="muted">
          ROUT not available: {column.note ?? "insufficient data"}. Q ={" "}
          {column.q}.
        </p>
        {column.notes.length > 0 && (
          <ul className="descriptive-notes">
            {column.notes.map((note, index) => (
              <li key={index}>{note}</li>
            ))}
          </ul>
        )}
      </section>
    );
  }
  const outliers = column.points.filter((point) => point.is_outlier);
  return (
    <section className="descriptive-column">
      <div className="row descriptive-column-header">
        <h3>{column.title}</h3>
        <span className="muted">
          n = {column.n} · missing = {column.missing} · non-numeric ={" "}
          {column.non_numeric}
        </span>
      </div>

      <dl className="stat-grid">
        <div>
          <dt>Q</dt>
          <dd>{column.q}</dd>
        </div>
        <div>
          <dt>Robust center</dt>
          <dd>{formatNumber(column.robust_center)}</dd>
        </div>
        <div>
          <dt>RSDR</dt>
          <dd>{formatNumber(column.rsdr)}</dd>
        </div>
        <div>
          <dt>Degrees of freedom</dt>
          <dd>{column.df}</dd>
        </div>
        <div>
          <dt>Outliers flagged</dt>
          <dd>{column.outlier_count}</dd>
        </div>
        <div>
          <dt>Trimmed n</dt>
          <dd>{column.trimmed_n}</dd>
        </div>
        <div>
          <dt>Trimmed mean</dt>
          <dd>{formatNumber(column.trimmed_mean)}</dd>
        </div>
        <div>
          <dt>Trimmed SD</dt>
          <dd>{formatNumber(column.trimmed_sd)}</dd>
        </div>
        <div>
          <dt>Trimmed SEM</dt>
          <dd>{formatNumber(column.trimmed_sem)}</dd>
        </div>
      </dl>

      <p>
        {outliers.length === 0 ? (
          <span>No outliers flagged.</span>
        ) : (
          <span>
            <strong>
              {outliers.length} outlier{outliers.length === 1 ? "" : "s"} flagged:
            </strong>{" "}
            {outliers
              .map(
                (point) =>
                  `row ${point.row_index + 1} (${formatNumber(point.value)})`,
              )
              .join(", ")}
            .
          </span>
        )}
      </p>

      <PointTable points={column.points} />

      {column.notes.length > 0 && (
        <ul className="descriptive-notes">
          {column.notes.map((note, index) => (
            <li key={index}>{note}</li>
          ))}
        </ul>
      )}
    </section>
  );
}

export default function RoutPanel({
  tableId,
  revision,
}: {
  tableId: number;
  revision: number;
}) {
  const [qDraft, setQDraft] = useState("0.01");
  const [applied, setApplied] = useState<RoutParams>(DEFAULT_PARAMS);
  const [formError, setFormError] = useState<string | null>(null);

  const resultQuery = useQuery({
    queryKey: ["rout", tableId, revision, applied],
    queryFn: () => computeRout(tableId, applied),
  });

  const applyParams = (event: FormEvent) => {
    event.preventDefault();
    const q = Number(qDraft);
    if (!Number.isFinite(q) || q <= 0 || q >= 1) {
      setFormError("Q must be between 0 and 1 (exclusive).");
      return;
    }
    setFormError(null);
    setApplied({ q });
  };

  return (
    <section className="card descriptive-panel">
      <div className="row">
        <div>
          <h2>ROUT outlier detection</h2>
          <p className="muted">
            Robust nonlinear regression outlier test for a constant model, using the
            Benjamini-Hochberg false discovery rate. Computed on the server from the saved
            table.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Recalculating…</span>}
      </div>

      <form className="table-form-row descriptive-controls" onSubmit={applyParams}>
        <div>
          <label htmlFor="rout-q">Q (false discovery rate)</label>
          <input
            id="rout-q"
            type="number"
            min="0.0001"
            max="0.9999"
            step="any"
            value={qDraft}
            onChange={(event) => setQDraft(event.target.value)}
          />
        </div>
        <button type="submit">Recalculate</button>
      </form>

      {formError && <p className="error">{formError}</p>}
      {resultQuery.isError && <p className="error">{errorMessage(resultQuery.error)}</p>}
      {resultQuery.isLoading && <p>Computing ROUT outlier detection…</p>}

      {resultQuery.data && (
        <div className="descriptive-results">
          <p className="muted">Options used: Q = {resultQuery.data.params.q}.</p>

          <div>
            <h3>Assumption checks</h3>
            <ul className="check-list">
              {resultQuery.data.checks.map((check) => (
                <li key={check.name} className={`check-item check-${check.status}`}>
                  <span className="check-badge">{checkStatusLabel(check.status)}</span>
                  <span>
                    <strong>{check.name}:</strong> {check.detail}
                  </span>
                </li>
              ))}
            </ul>
          </div>

          <div>
            <h3>Plain-language summary</h3>
            <div className="plain-summary">
              {resultQuery.data.summary.split("\n\n").map((paragraph, index) => (
                <p key={index}>{paragraph}</p>
              ))}
            </div>
          </div>

          {resultQuery.data.columns.map((column) => (
            <ColumnResult key={column.column_index} column={column} />
          ))}
        </div>
      )}
    </section>
  );
}
