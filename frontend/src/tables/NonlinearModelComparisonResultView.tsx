import type { ReactNode } from "react";

import type {
  AssumptionCheck,
  NonlinearModelComparisonFit,
  NonlinearModelComparisonResult,
  NonlinearParameterResult,
} from "../api/client";
import {
  nonlinearConstraintSummary,
  nonlinearEquationLabel,
  nonlinearNestedLabel,
  nonlinearWeightSummary,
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

function formatInitialValues(initialValues: Record<string, number>): string {
  return Object.entries(initialValues)
    .map(([name, value]) => `${name} = ${formatNumber(value)}`)
    .join(", ");
}

function ParameterTable({
  parameters,
  confidencePercent,
}: {
  parameters: NonlinearParameterResult[];
  confidencePercent: number;
}) {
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

function ModelComparisonTable({
  modelA,
  modelB,
}: {
  modelA: NonlinearModelComparisonFit;
  modelB: NonlinearModelComparisonFit;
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

function preferredLabel(
  preferred: "a" | "b" | "tie" | null,
  aLabel: string,
  bLabel: string,
): string {
  if (preferred === "a") return `Model A (${aLabel})`;
  if (preferred === "b") return `Model B (${bLabel})`;
  if (preferred === "tie") return "Tie";
  return "—";
}

export default function NonlinearModelComparisonResultView({
  result,
}: {
  result: NonlinearModelComparisonResult;
}) {
  const params = result.params;
  const confidencePercent = Number((params.confidence_level * 100).toPrecision(12));
  const modelAOptions = [
    nonlinearEquationLabel(params.model_a.equation),
    nonlinearConstraintSummary(
      params.model_a.fixed_values,
      params.model_a.bounds,
    ),
  ]
    .filter(Boolean)
    .join("; ");
  const modelBOptions = [
    nonlinearEquationLabel(params.model_b.equation),
    nonlinearConstraintSummary(
      params.model_b.fixed_values,
      params.model_b.bounds,
    ),
  ]
    .filter(Boolean)
    .join("; ");

  return (
    <div className="descriptive-results">
      <p className="muted">
        Options used: model A {modelAOptions}, model B {modelBOptions}, nested{" "}
        {nonlinearNestedLabel(params.nested)},{" "}
        {nonlinearWeightSummary(params.weight_by)}, alpha {params.alpha},
        confidence level {confidencePercent}%.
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

      {result.y_results.map((yr) => (
        <section key={yr.column_index} className="descriptive-column">
          <h3>
            {yr.title} (X: {yr.x_title})
          </h3>
          <dl className="stat-grid">
            <div>
              <dt>n pairs</dt>
              <dd>{yr.n_pairs}</dd>
            </div>
            <div>
              <dt>Missing pairs</dt>
              <dd>{yr.missing_pairs}</dd>
            </div>
            <div>
              <dt>Non-numeric pairs</dt>
              <dd>{yr.non_numeric_pairs}</dd>
            </div>
            <div>
              <dt>Weighted-out pairs</dt>
              <dd>{yr.weighted_out_pairs}</dd>
            </div>
          </dl>

          <h4>AICc comparison</h4>
          {yr.aicc_comparison.available ? (
            <dl className="stat-grid">
              <div>
                <dt>Preferred model</dt>
                <dd>
                  {preferredLabel(
                    yr.aicc_comparison.preferred,
                    yr.model_a.equation_label,
                    yr.model_b.equation_label,
                  )}
                </dd>
              </div>
              <div>
                <dt>Delta AICc (A)</dt>
                <dd>{formatNumber(yr.aicc_comparison.delta_aicc_a)}</dd>
              </div>
              <div>
                <dt>Delta AICc (B)</dt>
                <dd>{formatNumber(yr.aicc_comparison.delta_aicc_b)}</dd>
              </div>
              <div>
                <dt>Akaike weight (A)</dt>
                <dd>{formatNumber(yr.aicc_comparison.akaike_weight_a)}</dd>
              </div>
              <div>
                <dt>Akaike weight (B)</dt>
                <dd>{formatNumber(yr.aicc_comparison.akaike_weight_b)}</dd>
              </div>
            </dl>
          ) : (
            <p className="muted">
              Not available
              {yr.aicc_comparison.note ? `: ${yr.aicc_comparison.note}` : "."}
            </p>
          )}

          <h4>Extra sum-of-squares F test</h4>
          {yr.extra_sum_of_squares_f.available ? (
            <dl className="stat-grid">
              <div>
                <dt>F</dt>
                <dd>{formatNumber(yr.extra_sum_of_squares_f.f)}</dd>
              </div>
              <div>
                <dt>df numerator</dt>
                <dd>{formatNumber(yr.extra_sum_of_squares_f.df_numerator)}</dd>
              </div>
              <div>
                <dt>df denominator</dt>
                <dd>{formatNumber(yr.extra_sum_of_squares_f.df_denominator)}</dd>
              </div>
              <div>
                <dt>p-value</dt>
                <dd>{formatP(yr.extra_sum_of_squares_f.p_value)}</dd>
              </div>
            </dl>
          ) : (
            <p className="muted">
              Not available
              {yr.extra_sum_of_squares_f.note
                ? `: ${yr.extra_sum_of_squares_f.note}`
                : "."}
            </p>
          )}

          <h4>Model comparison</h4>
          <ModelComparisonTable modelA={yr.model_a} modelB={yr.model_b} />

          <h4>Model A: {yr.model_a.equation_label}</h4>
          <p className="muted">{yr.model_a.formula}</p>
          {yr.model_a.available ? (
            <>
              {Object.keys(yr.model_a.initial_values).length > 0 && (
                <p className="muted">
                  Starting values: {formatInitialValues(yr.model_a.initial_values)}
                </p>
              )}
              <ParameterTable
                parameters={yr.model_a.parameters}
                confidencePercent={confidencePercent}
              />
            </>
          ) : (
            <p className="muted">
              Not available{yr.model_a.note ? `: ${yr.model_a.note}` : "."}
            </p>
          )}

          <h4>Model B: {yr.model_b.equation_label}</h4>
          <p className="muted">{yr.model_b.formula}</p>
          {yr.model_b.available ? (
            <>
              {Object.keys(yr.model_b.initial_values).length > 0 && (
                <p className="muted">
                  Starting values: {formatInitialValues(yr.model_b.initial_values)}
                </p>
              )}
              <ParameterTable
                parameters={yr.model_b.parameters}
                confidencePercent={confidencePercent}
              />
            </>
          ) : (
            <p className="muted">
              Not available{yr.model_b.note ? `: ${yr.model_b.note}` : "."}
            </p>
          )}
        </section>
      ))}
    </div>
  );
}
