import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  ApiError,
  computeSimpleLinearRegression,
  type AssumptionCheck,
  type SimpleLinearRegressionParams,
} from "../api/client";

const DEFAULT_PARAMS: SimpleLinearRegressionParams = {
  confidence_level: 0.95,
  alpha: 0.05,
};

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "Simple linear regression could not be computed.";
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

export default function SimpleLinearRegressionPanel({
  tableId,
  revision,
}: {
  tableId: number;
  revision: number;
}) {
  const [draft, setDraft] = useState<{ confidencePercent: string; alpha: string }>({
    confidencePercent: "95",
    alpha: "0.05",
  });
  const [applied, setApplied] = useState<SimpleLinearRegressionParams>(DEFAULT_PARAMS);
  const [formError, setFormError] = useState<string | null>(null);

  const resultQuery = useQuery({
    queryKey: ["simple-linear-regression", tableId, revision, applied],
    queryFn: () => computeSimpleLinearRegression(tableId, applied),
  });

  const applyParams = (event: FormEvent) => {
    event.preventDefault();
    const confidencePercent = Number(draft.confidencePercent);
    if (!Number.isFinite(confidencePercent) || confidencePercent <= 0 || confidencePercent >= 100) {
      setFormError("Confidence level must be between 0 and 100 (exclusive).");
      return;
    }
    const alpha = Number(draft.alpha);
    if (!Number.isFinite(alpha) || alpha <= 0 || alpha >= 1) {
      setFormError("Alpha must be between 0 and 1 (exclusive).");
      return;
    }
    setFormError(null);
    setApplied({ confidence_level: confidencePercent / 100, alpha });
  };

  return (
    <section className="card descriptive-panel">
      <div className="row">
        <div>
          <h2>Simple linear regression and correlation</h2>
          <p className="muted">
            Computed on the server from the saved XY table; results update after each save.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Recalculating…</span>}
      </div>

      <form className="table-form-row descriptive-controls" onSubmit={applyParams}>
        <div>
          <label htmlFor="slr-confidence">Confidence level (%)</label>
          <input
            id="slr-confidence"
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
          <label htmlFor="slr-alpha">Alpha</label>
          <input
            id="slr-alpha"
            type="number"
            min="0.001"
            max="0.999"
            step="any"
            value={draft.alpha}
            onChange={(event) => setDraft({ ...draft, alpha: event.target.value })}
          />
        </div>
        <button type="submit">Recalculate</button>
      </form>

      {formError && <p className="error">{formError}</p>}
      {resultQuery.isError && <p className="error">{errorMessage(resultQuery.error)}</p>}
      {resultQuery.isLoading && <p>Computing simple linear regression…</p>}

      {resultQuery.data && (
        <div className="descriptive-results">
          <p className="muted">{resultQuery.data.summary}</p>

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

          {resultQuery.data.y_results.map((yr) => (
            <section key={yr.column_index} className="descriptive-column">
              <h3>{yr.title}</h3>
              <dl className="stat-grid">
                <div>
                  <dt>Pearson r</dt>
                  <dd>{formatNumber(yr.correlation.pearson_r)}</dd>
                </div>
                <div>
                  <dt>Pearson p</dt>
                  <dd>{formatP(yr.correlation.pearson_p_value)}</dd>
                </div>
                <div>
                  <dt>Spearman rho</dt>
                  <dd>{formatNumber(yr.correlation.spearman_rho)}</dd>
                </div>
                <div>
                  <dt>Slope</dt>
                  <dd>{formatNumber(yr.regression.slope)}</dd>
                </div>
                <div>
                  <dt>Intercept</dt>
                  <dd>{formatNumber(yr.regression.intercept)}</dd>
                </div>
                <div>
                  <dt>R squared</dt>
                  <dd>{formatNumber(yr.regression.r_squared)}</dd>
                </div>
              </dl>
            </section>
          ))}
        </div>
      )}
    </section>
  );
}
