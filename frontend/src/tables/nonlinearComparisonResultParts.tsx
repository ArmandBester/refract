import type { ReactNode } from "react";

import type { NonlinearParameterResult } from "../api/client";
import {
  formatInterval,
  formatNumber,
  formatP,
  type ComparisonFitSummary,
} from "./nonlinearComparisonFormat";

export function ParameterTable({
  parameters,
  confidencePercent,
}: {
  parameters: NonlinearParameterResult[];
  confidencePercent: number;
}) {
  if (parameters.length === 0) return <p className="muted">No parameters.</p>;
  return (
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
          {parameters.map((parameter) => (
            <tr key={parameter.name}>
              <td>{parameter.name}</td>
              <td>{formatNumber(parameter.estimate)}</td>
              <td>{formatNumber(parameter.standard_error)}</td>
              <td>{formatNumber(parameter.t)}</td>
              <td>{formatP(parameter.p_value)}</td>
              <td>{formatInterval(parameter.ci_lower, parameter.ci_upper)}</td>
              <td>{parameter.fixed ? "Fixed" : "Fitted"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function ModelSummaryRow({
  label,
  a,
  b,
}: {
  label: string;
  a: ReactNode;
  b: ReactNode;
}) {
  return (
    <tr>
      <th>{label}</th>
      <td>{a}</td>
      <td>{b}</td>
    </tr>
  );
}

export function ModelComparisonTable({
  modelA,
  modelB,
}: {
  modelA: ComparisonFitSummary;
  modelB: ComparisonFitSummary;
}) {
  return (
    <div className="table-scroll">
      <table className="data-table">
        <thead>
          <tr>
            <th>Statistic</th>
            <th>Model A</th>
            <th>Model B</th>
          </tr>
        </thead>
        <tbody>
          <ModelSummaryRow
            label="Equation"
            a={modelA.equation_label}
            b={modelB.equation_label}
          />
          <ModelSummaryRow
            label="Available"
            a={modelA.available ? "yes" : "no"}
            b={modelB.available ? "yes" : "no"}
          />
          <ModelSummaryRow label="n" a={modelA.n} b={modelB.n} />
          <ModelSummaryRow
            label="Fitted parameters"
            a={modelA.fitted_parameter_count}
            b={modelB.fitted_parameter_count}
          />
          <ModelSummaryRow
            label="Residual df"
            a={formatNumber(modelA.residual_degrees_of_freedom)}
            b={formatNumber(modelB.residual_degrees_of_freedom)}
          />
          <ModelSummaryRow
            label="RSS"
            a={formatNumber(modelA.rss)}
            b={formatNumber(modelB.rss)}
          />
          <ModelSummaryRow
            label="R squared"
            a={formatNumber(modelA.r_squared)}
            b={formatNumber(modelB.r_squared)}
          />
          <ModelSummaryRow
            label="Adjusted R squared"
            a={formatNumber(modelA.adjusted_r_squared)}
            b={formatNumber(modelB.adjusted_r_squared)}
          />
          <ModelSummaryRow
            label="Residual SE"
            a={formatNumber(modelA.residual_standard_error)}
            b={formatNumber(modelB.residual_standard_error)}
          />
          <ModelSummaryRow
            label="AIC"
            a={formatNumber(modelA.aic)}
            b={formatNumber(modelB.aic)}
          />
          <ModelSummaryRow
            label="AICc"
            a={formatNumber(modelA.aicc)}
            b={formatNumber(modelB.aicc)}
          />
          <ModelSummaryRow
            label="Note"
            a={modelA.note ?? "—"}
            b={modelB.note ?? "—"}
          />
        </tbody>
      </table>
    </div>
  );
}
