import type { ReactNode } from "react";

import type { AssumptionCheck, DemingRegressionResult } from "../api/client";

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

function formatInterval(lower: number | null, upper: number | null): string {
  if (lower === null || upper === null) return "—";
  return `[${formatNumber(lower)}, ${formatNumber(upper)}]`;
}

function checkStatusLabel(status: AssumptionCheck["status"]): string {
  return status === "not_applicable" ? "not applicable" : status;
}

function Stat({ label, value }: { label: string; value: ReactNode }) {
  return (
    <div>
      <dt>{label}</dt>
      <dd>{value}</dd>
    </div>
  );
}

export default function DemingRegressionResultView({
  result,
}: {
  result: DemingRegressionResult;
}) {
  const params = result.params;
  const confidencePercent = Number((params.confidence_level * 100).toPrecision(12));

  return (
    <div className="descriptive-results">
      <p className="muted">
        Options used: alpha {params.alpha}, confidence level {confidencePercent}%,
        error variance ratio {params.error_variance_ratio}. X = {result.x_column_title},
        Y = {result.y_column_title}.
      </p>

      <div>
        <h3>Plain-language summary</h3>
        <div className="plain-summary">
          <p>{result.summary}</p>
        </div>
      </div>

      <div>
        <h3>Assumption checks</h3>
        <ul className="check-list">
          {result.checks.map((check) => (
            <li key={check.name} className={`check-item check-${check.status}`}>
              <span className="check-badge">{checkStatusLabel(check.status)}</span>
              <span>
                <strong>{check.name}:</strong> {check.detail}
              </span>
            </li>
          ))}
        </ul>
      </div>

      <section className="descriptive-column">
        <h3>
          {result.y_column_title} vs {result.x_column_title}
        </h3>

        <dl className="stat-grid">
          <Stat label="n pairs" value={result.n_pairs} />
          <Stat label="Missing pairs" value={result.missing_pairs} />
          <Stat label="Non-numeric pairs" value={result.non_numeric_pairs} />
          <Stat label="CI method" value={result.confidence_interval_method} />
          <Stat label="Residual df" value={formatNumber(result.residual_degrees_of_freedom)} />
        </dl>

        <h4>Fit</h4>
        {result.available ? (
          <dl className="stat-grid">
            <Stat label="Slope" value={formatNumber(result.slope)} />
            <Stat
              label="Slope SE"
              value={formatNumber(result.slope_standard_error)}
            />
            <Stat
              label={`Slope ${confidencePercent}% CI`}
              value={formatInterval(result.slope_ci_lower, result.slope_ci_upper)}
            />
            <Stat label="Intercept" value={formatNumber(result.intercept)} />
            <Stat
              label="Intercept SE"
              value={formatNumber(result.intercept_standard_error)}
            />
            <Stat
              label={`Intercept ${confidencePercent}% CI`}
              value={formatInterval(
                result.intercept_ci_lower,
                result.intercept_ci_upper,
              )}
            />
          </dl>
        ) : (
          <p className="muted">
            Not available{result.note ? `: ${result.note}` : "."}
          </p>
        )}
        {result.available && result.note && <p className="muted">{result.note}</p>}

        <h4>Residual diagnostics</h4>
        <dl className="stat-grid">
          <Stat
            label="Shapiro-Wilk statistic"
            value={formatNumber(result.diagnostics.shapiro_wilk_statistic)}
          />
          <Stat
            label="Shapiro-Wilk p-value"
            value={formatP(result.diagnostics.shapiro_wilk_p_value)}
          />
          <Stat label="Runs" value={formatNumber(result.diagnostics.runs)} />
          <Stat
            label="Expected runs"
            value={formatNumber(result.diagnostics.expected_runs)}
          />
          <Stat label="Runs z" value={formatNumber(result.diagnostics.runs_z)} />
          <Stat
            label="Runs p-value"
            value={formatP(result.diagnostics.runs_p_value)}
          />
        </dl>

        <h4>Residuals</h4>
        {result.diagnostics.residuals.length > 0 ? (
          <div className="table-scroll">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Pair</th>
                  <th>Residual</th>
                </tr>
              </thead>
              <tbody>
                {result.diagnostics.residuals.map((residual, index) => (
                  <tr key={index}>
                    <td>{index + 1}</td>
                    <td>{formatNumber(residual)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="muted">No residuals computed.</p>
        )}
      </section>
    </div>
  );
}
