import type {
  GlobalComparisonFit,
  GlobalNonlinearModelComparisonResult,
} from "../api/client";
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
  nonlinearSharedSummary,
  nonlinearWeightSummary,
} from "./nonlinearEquations";

function modelOptions(
  spec: GlobalNonlinearModelComparisonResult["params"]["model_a"],
): string {
  const equation = spec.custom_equation
    ? `User-defined equation Y = ${spec.custom_equation.expression}`
    : nonlinearEquationLabel(spec.equation);
  return [
    equation,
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

      {result.plot && (
        <div>
          <h3>Model curves by Y column</h3>
          <p className="muted">
            Observed points and both fitted models for each Y column.
          </p>
          <PlotlyChart figure={result.plot} />
          <AnalysisFigureExportControls
            figure={result.plot}
            filenameStem={`${result.table_name}-global-model-comparison-curves`}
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
            filenameStem={`${result.table_name}-global-model-comparison-residuals`}
          />
        </div>
      )}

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
