import type { NonlinearModelComparisonResult } from "../api/client";
import AnalysisFigureExportControls from "./AnalysisFigureExportControls";
import PlotlyChart from "./PlotlyChart";
import {
  checkStatusLabel,
  formatInitialValues,
  formatNumber,
  formatP,
} from "./nonlinearComparisonFormat";
import {
  ModelComparisonTable,
  ParameterTable,
} from "./nonlinearComparisonResultParts";
import {
  nonlinearConstraintSummary,
  nonlinearEquationLabel,
  nonlinearNestedLabel,
  nonlinearWeightSummary,
} from "./nonlinearEquations";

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
  const modelAEquation = params.model_a.custom_equation
    ? `User-defined equation Y = ${params.model_a.custom_equation.expression}`
    : nonlinearEquationLabel(params.model_a.equation);
  const modelBEquation = params.model_b.custom_equation
    ? `User-defined equation Y = ${params.model_b.custom_equation.expression}`
    : nonlinearEquationLabel(params.model_b.equation);
  const modelAOptions = [
    modelAEquation,
    nonlinearConstraintSummary(
      params.model_a.fixed_values,
      params.model_a.bounds,
    ),
  ]
    .filter(Boolean)
    .join("; ");
  const modelBOptions = [
    modelBEquation,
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

      {result.plot && (
        <div>
          <h3>Model curves by Y column</h3>
          <p className="muted">
            Observed points and both fitted models for each Y column.
          </p>
          <PlotlyChart figure={result.plot} />
          <AnalysisFigureExportControls
            figure={result.plot}
            filenameStem={`${result.table_name}-model-comparison-curves`}
          />
        </div>
      )}

      {result.residual_plot && (
        <div>
          <h3>Residual plots</h3>
          <p className="muted">
            Standardized residuals of both models against X, fitted values, observation
            order, and normal theoretical quantiles for each Y column.
          </p>
          <PlotlyChart figure={result.residual_plot} />
          <AnalysisFigureExportControls
            figure={result.residual_plot}
            filenameStem={`${result.table_name}-model-comparison-residuals`}
          />
        </div>
      )}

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
