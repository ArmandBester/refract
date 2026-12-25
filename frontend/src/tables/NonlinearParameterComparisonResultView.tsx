import type { ReactNode } from "react";

import type {
  AssumptionCheck,
  NonlinearParameterComparisonResult,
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

export default function NonlinearParameterComparisonResultView({
  result,
}: {
  result: NonlinearParameterComparisonResult;
}) {
  const params = result.params;
  const confidencePercent = Number((params.confidence_level * 100).toPrecision(12));
  const constraintSummary = nonlinearConstraintSummary(
    params.fixed_values,
    params.bounds,
  );
  const comparison = result.comparison;
  const datasetA = result.datasets[0];
  const datasetB = result.datasets[1];
  const equationDescription = params.custom_equation
    ? `user-defined equation Y = ${params.custom_equation.expression}`
    : nonlinearEquationLabel(params.equation);

  return (
    <div className="descriptive-results">
      <p className="muted">
        Options used: equation {equationDescription}, parameter{" "}
        {params.parameter}, confidence level {confidencePercent}%, alpha{" "}
        {params.alpha}. X = {result.x_column_title}, dataset A = {datasetA.title},
        dataset B = {datasetB.title}.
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

      <section className="descriptive-column">
        <h3>Parameter comparison</h3>
        {comparison.available ? (
          <dl className="stat-grid">
            <Stat
              label={`${datasetA.title} estimate`}
              value={formatNumber(comparison.estimate_a)}
            />
            <Stat
              label={`${datasetA.title} SE`}
              value={formatNumber(comparison.standard_error_a)}
            />
            <Stat label={`${datasetA.title} df`} value={formatNumber(comparison.df_a)} />
            <Stat
              label={`${datasetB.title} estimate`}
              value={formatNumber(comparison.estimate_b)}
            />
            <Stat
              label={`${datasetB.title} SE`}
              value={formatNumber(comparison.standard_error_b)}
            />
            <Stat label={`${datasetB.title} df`} value={formatNumber(comparison.df_b)} />
            <Stat label="Difference (A - B)" value={formatNumber(comparison.difference)} />
            <Stat
              label="SE of difference"
              value={formatNumber(comparison.standard_error_difference)}
            />
            <Stat
              label={`t(${comparison.df})`}
              value={formatNumber(comparison.t)}
            />
            <Stat label="p-value" value={formatP(comparison.p_value)} />
            <Stat label="CI lower" value={formatNumber(comparison.ci_lower)} />
            <Stat label="CI upper" value={formatNumber(comparison.ci_upper)} />
          </dl>
        ) : (
          <p className="muted">
            Not available{comparison.note ? `: ${comparison.note}` : "."}
          </p>
        )}
        {comparison.available && comparison.note && (
          <p className="muted">{comparison.note}</p>
        )}
      </section>

      {result.datasets.map((dataset) => (
        <section key={dataset.column_index} className="descriptive-column">
          <h3>{dataset.title} fit</h3>
          {dataset.fit.available ? (
            <>
              <p className="muted">
                {dataset.fit.equation_label}: {dataset.fit.formula}. n ={" "}
                {dataset.fit.n}, residual df = {dataset.fit.residual_degrees_of_freedom},
                R squared = {formatNumber(dataset.fit.r_squared)}. Pairs ={" "}
                {dataset.n_pairs}, missing = {dataset.missing_pairs}, non-numeric ={" "}
                {dataset.non_numeric_pairs}.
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
                      <th>CI lower</th>
                      <th>CI upper</th>
                      <th>Fixed</th>
                    </tr>
                  </thead>
                  <tbody>
                    {dataset.fit.parameters.map((entry) => (
                      <tr key={entry.name}>
                        <td>{entry.name}</td>
                        <td>{formatNumber(entry.estimate)}</td>
                        <td>{formatNumber(entry.standard_error)}</td>
                        <td>{formatNumber(entry.t)}</td>
                        <td>{formatP(entry.p_value)}</td>
                        <td>{formatNumber(entry.ci_lower)}</td>
                        <td>{formatNumber(entry.ci_upper)}</td>
                        <td>{entry.fixed ? "Yes" : "No"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {dataset.fit.note && <p className="muted">{dataset.fit.note}</p>}
            </>
          ) : (
            <p className="muted">
              Not available{dataset.fit.note ? `: ${dataset.fit.note}` : "."}
            </p>
          )}
        </section>
      ))}
    </div>
  );
}
