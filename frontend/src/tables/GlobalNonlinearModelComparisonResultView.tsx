import type { ReactNode } from "react";

import type {
  AssumptionCheck,
  GlobalComparisonFit,
  GlobalNonlinearModelComparisonResult,
  NonlinearParameterResult,
} from "../api/client";
import {
  nonlinearConstraintSummary,
  nonlinearEquationLabel,
  nonlinearNestedLabel,
  nonlinearSharedSummary,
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

function ModelComparisonTable({
  modelA,
  modelB,
}: {
  modelA: GlobalComparisonFit;
  modelB: GlobalComparisonFit;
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

function modelOptions(
  spec: GlobalNonlinearModelComparisonResult["params"]["model_a"],
): string {
  return [
    nonlinearEquationLabel(spec.equation),
    nonlinearSharedSummary(spec.shared_parameters),
    nonlinearConstraintSummary(spec.fixed_values, spec.bounds),
  ]
    .filter(Boolean)
    .join("; ");
}

function ModelDetail({
  label,
  model,
  confidencePercent,
}: {
  label: string;
  model: GlobalComparisonFit;
  confidencePercent: number;
}) {
  return (
    <section className="descriptive-column">
      <h3>
        {label}: {model.equation_label}
      </h3>
      <p className="muted">{model.formula}</p>
      {model.available ? (
        <>
          {Object.keys(model.initial_values).length > 0 && (
            <p className="muted">
              Starting values: {formatInitialValues(model.initial_values)}
            </p>
          )}
          <h4>Shared and fixed parameters</h4>
          <ParameterTable
            parameters={model.parameters}
            confidencePercent={confidencePercent}
          />
          {model.y_results.map((yr) => (
            <div key={yr.column_index}>
              <h4>
                {yr.title} (X: {yr.x_title})
              </h4>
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
                <div>
                  <dt>R squared</dt>
                  <dd>{formatNumber(yr.r_squared)}</dd>
                </div>
              </dl>
              {Object.keys(yr.initial_values).length > 0 && (
                <p className="muted">
                  Starting values: {formatInitialValues(yr.initial_values)}
                </p>
              )}
              <ParameterTable
                parameters={yr.parameters}
                confidencePercent={confidencePercent}
              />
            </div>
          ))}
        </>
      ) : (
        <p className="muted">
          Not available{model.note ? `: ${model.note}` : "."}
        </p>
      )}
    </section>
  );
}

export default function GlobalNonlinearModelComparisonResultView({
  result,
}: {
  result: GlobalNonlinearModelComparisonResult;
}) {
  const params = result.params;
  const confidencePercent = Number((params.confidence_level * 100).toPrecision(12));
  return (
    <div className="descriptive-results">
      <p className="muted">
        Options used: model A {modelOptions(params.model_a)}, model B{" "}
        {modelOptions(params.model_b)}, nested {nonlinearNestedLabel(params.nested)}
        , {nonlinearWeightSummary(params.weight_by)}, alpha {params.alpha},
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

      <div>
        <h3>Global model comparison</h3>
        <ModelComparisonTable modelA={result.model_a} modelB={result.model_b} />
      </div>

      <div>
        <h3>AICc comparison</h3>
        {result.aicc_comparison.available ? (
          <dl className="stat-grid">
            <div>
              <dt>Delta AICc (A)</dt>
              <dd>{formatNumber(result.aicc_comparison.delta_aicc_a)}</dd>
            </div>
            <div>
              <dt>Delta AICc (B)</dt>
              <dd>{formatNumber(result.aicc_comparison.delta_aicc_b)}</dd>
            </div>
            <div>
              <dt>Akaike weight (A)</dt>
              <dd>{formatNumber(result.aicc_comparison.akaike_weight_a)}</dd>
            </div>
            <div>
              <dt>Akaike weight (B)</dt>
              <dd>{formatNumber(result.aicc_comparison.akaike_weight_b)}</dd>
            </div>
            <div>
              <dt>Preferred model</dt>
              <dd>{result.aicc_comparison.preferred ?? "—"}</dd>
            </div>
          </dl>
        ) : (
          <p className="muted">
            Not available
            {result.aicc_comparison.note
              ? `: ${result.aicc_comparison.note}`
              : "."}
          </p>
        )}
      </div>

      <div>
        <h3>Extra sum-of-squares F test</h3>
        {result.extra_sum_of_squares_f.available ? (
          <dl className="stat-grid">
            <div>
              <dt>F</dt>
              <dd>{formatNumber(result.extra_sum_of_squares_f.f)}</dd>
            </div>
            <div>
              <dt>df numerator</dt>
              <dd>{formatNumber(result.extra_sum_of_squares_f.df_numerator)}</dd>
            </div>
            <div>
              <dt>df denominator</dt>
              <dd>{formatNumber(result.extra_sum_of_squares_f.df_denominator)}</dd>
            </div>
            <div>
              <dt>p-value</dt>
              <dd>{formatP(result.extra_sum_of_squares_f.p_value)}</dd>
            </div>
          </dl>
        ) : (
          <p className="muted">
            Not available
            {result.extra_sum_of_squares_f.note
              ? `: ${result.extra_sum_of_squares_f.note}`
              : "."}
          </p>
        )}
      </div>

      <ModelDetail
        label="Model A"
        model={result.model_a}
        confidencePercent={confidencePercent}
      />
      <ModelDetail
        label="Model B"
        model={result.model_b}
        confidencePercent={confidencePercent}
      />
    </div>
  );
}
