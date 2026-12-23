import type { ReactNode } from "react";

import type {
  AssumptionCheck,
  NonlinearRegressionResult,
} from "../api/client";
import {
  nonlinearConstraintSummary,
  nonlinearEquationLabel,
} from "./nonlinearEquations";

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

export default function NonlinearRegressionResultView({
  result,
}: {
  result: NonlinearRegressionResult;
}) {
  const params = result.params;
  const confidencePercent = Number((params.confidence_level * 100).toPrecision(12));
  const constraintSummary = nonlinearConstraintSummary(
    params.fixed_values,
    params.bounds,
  );

  return (
    <div className="descriptive-results">
      <p className="muted">
        Options used: equation {nonlinearEquationLabel(params.equation)}, alpha{" "}
        {params.alpha}, confidence level {confidencePercent}%.
        {constraintSummary ? ` ${constraintSummary}.` : ""}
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

      {result.y_results.map((yr) => {
        const fit = yr.fit;
        const diag = yr.diagnostics;
        return (
          <section key={yr.column_index} className="descriptive-column">
            <h3>
              {yr.title} (X: {yr.x_title})
            </h3>

            <dl className="stat-grid">
              <Stat label="n pairs" value={yr.n_pairs} />
              <Stat label="Missing pairs" value={yr.missing_pairs} />
              <Stat label="Non-numeric pairs" value={yr.non_numeric_pairs} />
              <Stat label="Equation" value={fit.equation_label} />
            </dl>
            <p className="muted">{fit.formula}</p>

            <h4>Fit</h4>
            {fit.available ? (
              <>
                <dl className="stat-grid">
                  <Stat label="R squared" value={formatNumber(fit.r_squared)} />
                  <Stat
                    label="Adjusted R squared"
                    value={formatNumber(fit.adjusted_r_squared)}
                  />
                  <Stat
                    label="Residual SE"
                    value={formatNumber(fit.residual_standard_error)}
                  />
                  <Stat
                    label="Model parameters"
                    value={formatNumber(fit.parameter_count)}
                  />
                  <Stat
                    label="Fitted parameters"
                    value={formatNumber(fit.fitted_parameter_count)}
                  />
                  <Stat
                    label="Residual df"
                    value={formatNumber(fit.residual_degrees_of_freedom)}
                  />
                </dl>

                <p className="muted">
                  Starting values:{" "}
                  {Object.entries(fit.initial_values)
                    .map(([name, value]) => `${name} = ${formatNumber(value)}`)
                    .join(", ")}
                </p>

                <div className="table-scroll">
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>Parameter</th>
                        <th>Estimate</th>
                        <th>SE</th>
                        <th>t</th>
                        <th>p-value</th>
                        <th>{confidencePercent}% CI</th>
                        <th>Status</th>
                      </tr>
                    </thead>
                    <tbody>
                      {fit.parameters.map((parameter) => (
                        <tr key={parameter.name}>
                          <td>{parameter.name}</td>
                          <td>{formatNumber(parameter.estimate)}</td>
                          <td>{formatNumber(parameter.standard_error)}</td>
                          <td>{formatNumber(parameter.t)}</td>
                          <td>{formatP(parameter.p_value)}</td>
                          <td>
                            {formatInterval(parameter.ci_lower, parameter.ci_upper)}
                          </td>
                          <td>{parameter.fixed ? "Fixed" : "Fitted"}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                {fit.note && <p className="muted">{fit.note}</p>}
              </>
            ) : (
              <p className="muted">
                Not available{fit.note ? `: ${fit.note}` : "."}
              </p>
            )}

            <h4>Residual diagnostics</h4>
            <dl className="stat-grid">
              <Stat
                label="Shapiro-Wilk statistic"
                value={formatNumber(diag.shapiro_wilk_statistic)}
              />
              <Stat
                label="Shapiro-Wilk p-value"
                value={formatP(diag.shapiro_wilk_p_value)}
              />
              <Stat label="Runs" value={formatNumber(diag.runs)} />
              <Stat label="Expected runs" value={formatNumber(diag.expected_runs)} />
              <Stat label="Runs z" value={formatNumber(diag.runs_z)} />
              <Stat label="Runs p-value" value={formatP(diag.runs_p_value)} />
            </dl>

            <div>
              <h4>Residuals</h4>
              {diag.residuals.length > 0 ? (
                <div className="table-scroll">
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>Pair</th>
                        <th>Residual</th>
                      </tr>
                    </thead>
                    <tbody>
                      {diag.residuals.map((residual, index) => (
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
            </div>
          </section>
        );
      })}
    </div>
  );
}
