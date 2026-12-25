import type { ReactNode } from "react";

import type {
  AssumptionCheck,
  NonlinearDiagnostics,
  NonlinearInterpolationResult,
  NonlinearParameterResult,
  NonlinearRegressionResult,
  NonlinearRoutResult,
} from "../api/client";
import AnalysisFigureExportControls from "./AnalysisFigureExportControls";
import AnalysisTableExportButton from "./AnalysisTableExportButton";
import PlotlyChart from "./PlotlyChart";
import {
  nonlinearConstraintSummary,
  nonlinearEquationLabel,
  nonlinearInterpolationSummary,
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

function Stat({ label, value }: { label: string; value: ReactNode }) {
  return (
    <div>
      <dt>{label}</dt>
      <dd>{value}</dd>
    </div>
  );
}

function formatInitialValues(initialValues: Record<string, number>): string {
  return Object.entries(initialValues)
    .map(([name, value]) => `${name} = ${formatNumber(value)}`)
    .join(", ");
}

function ciMethodLabel(ciMethod: string): string {
  return ciMethod === "profile" ? "profile likelihood" : "Wald";
}

function ParameterTable({
  parameters,
  confidencePercent,
  ciMethod,
}: {
  parameters: NonlinearParameterResult[];
  confidencePercent: number;
  ciMethod: string;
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
            <th>
              {confidencePercent}% {ciMethod === "profile" ? "profile" : "Wald"} CI
            </th>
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

function InterpolationTable({
  points,
  confidencePercent,
}: {
  points: NonlinearInterpolationResult[];
  confidencePercent: number;
}) {
  if (points.length === 0) return null;
  return (
    <div>
      <h4>Interpolation</h4>
      <div className="table-scroll">
        <table className="data-table">
          <thead>
            <tr>
              <th>Target Y</th>
              <th>X</th>
              <th>{confidencePercent}% CI for X</th>
            </tr>
          </thead>
          <tbody>
            {points.map((point, index) => (
              <tr key={index}>
                <td>{formatNumber(point.target_y)}</td>
                <td>{formatNumber(point.x)}</td>
                <td>{formatInterval(point.ci_lower, point.ci_upper)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function RoutBlock({ rout }: { rout: NonlinearRoutResult }) {
  return (
    <div>
      <h4>ROUT outlier detection</h4>
      <dl className="stat-grid">
        <Stat label="FDR q" value={formatNumber(rout.q)} />
        <Stat label="Robust RSDR" value={formatNumber(rout.rsdr)} />
        <Stat label="df" value={rout.df} />
        <Stat label="Tested points" value={rout.tested_count} />
        <Stat label="Outliers flagged" value={rout.outlier_count} />
        <Stat label="Kept n" value={rout.kept_n} />
      </dl>
      {rout.robust_parameters.length > 0 && (
        <p className="muted">
          Robust estimates:{" "}
          {rout.robust_parameters
            .map((parameter) => `${parameter.name} = ${formatNumber(parameter.estimate)}`)
            .join(", ")}
        </p>
      )}
      <div className="table-scroll">
        <table className="data-table">
          <thead>
            <tr>
              <th>Row</th>
              <th>X</th>
              <th>Y</th>
              <th>Robust residual</th>
              <th>t ratio</th>
              <th>p-value</th>
              <th>Threshold</th>
              <th>Tested</th>
              <th>Outlier</th>
            </tr>
          </thead>
          <tbody>
            {rout.points.map((point) => (
              <tr key={point.row_index}>
                <td>{point.row_index + 1}</td>
                <td>{formatNumber(point.x)}</td>
                <td>{formatNumber(point.y)}</td>
                <td>{formatNumber(point.robust_residual)}</td>
                <td>{formatNumber(point.t_ratio)}</td>
                <td>{formatP(point.p_value)}</td>
                <td>{formatNumber(point.threshold)}</td>
                <td>{point.tested ? "Yes" : "No"}</td>
                <td>{point.is_outlier ? "Yes" : "No"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function DiagnosticsBlock({
  diag,
  filenameStem,
}: {
  diag: NonlinearDiagnostics;
  filenameStem: string;
}) {
  return (
    <>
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
        {diag.residuals.length > 0 && (
          <AnalysisTableExportButton
            filenameStem={filenameStem}
            columns={["Pair", "Residual"]}
            rows={diag.residuals.map((residual, index) => [index + 1, residual])}
          />
        )}
      </div>
    </>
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
  const sharedSummary = nonlinearSharedSummary(params.shared_parameters);
  const interpolationSummary = nonlinearInterpolationSummary(
    params.interpolation_y,
  );
  const weightSummary = nonlinearWeightSummary(params.weight_by);
  const ciMethod = params.ci_method ?? "wald";
  const robustSummary =
    params.robust_method === "rout"
      ? `ROUT outlier test at q = ${formatNumber(params.rout_q ?? 0.01)}`
      : "No robust outlier test";
  const customSummary = params.custom_equation
    ? `User-defined equation Y = ${params.custom_equation.expression}`
    : null;

  return (
    <div className="descriptive-results">
      <p className="muted">
        Options used: equation {nonlinearEquationLabel(params.equation)}, alpha{" "}
        {params.alpha}, confidence level {confidencePercent}%, parameter CI method{" "}
        {ciMethodLabel(ciMethod)}, {robustSummary}.
        {customSummary ? ` ${customSummary}.` : ""}
        {sharedSummary ? ` ${sharedSummary}.` : ""}
        {constraintSummary ? ` ${constraintSummary}.` : ""}
        {interpolationSummary ? ` ${interpolationSummary}.` : ""}
        {weightSummary ? ` ${weightSummary}.` : ""}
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

      {result.global_fit && (
        <>
          <section className="descriptive-column">
            <h3>
              Global fit ({result.global_fit.y_count} Y columns):{" "}
              {result.global_fit.equation_label}
            </h3>
            <p className="muted">{result.global_fit.formula}</p>
            {result.global_fit.available ? (
              <>
                <dl className="stat-grid">
                  <Stat label="Total n pairs" value={result.global_fit.n} />
                  <Stat label="Y columns" value={result.global_fit.y_count} />
                  <Stat
                    label="R squared"
                    value={formatNumber(result.global_fit.r_squared)}
                  />
                  <Stat
                    label="Adjusted R squared"
                    value={formatNumber(result.global_fit.adjusted_r_squared)}
                  />
                  <Stat
                    label="Residual SE"
                    value={formatNumber(result.global_fit.residual_standard_error)}
                  />
                  <Stat
                    label="Model parameters"
                    value={formatNumber(result.global_fit.parameter_count)}
                  />
                  <Stat
                    label="Fitted parameters"
                    value={formatNumber(result.global_fit.fitted_parameter_count)}
                  />
                  <Stat
                    label="Residual df"
                    value={formatNumber(result.global_fit.residual_degrees_of_freedom)}
                  />
                </dl>
                <p className="muted">
                  Starting values: {formatInitialValues(result.global_fit.initial_values)}
                </p>
                {result.global_fit.parameters.length > 0 && (
                  <ParameterTable
                    parameters={result.global_fit.parameters}
                    confidencePercent={confidencePercent}
                    ciMethod={ciMethod}
                  />
                )}
                {result.global_fit.note && (
                  <p className="muted">{result.global_fit.note}</p>
                )}
              </>
            ) : (
              <p className="muted">
                Not available{result.global_fit.note ? `: ${result.global_fit.note}` : "."}
              </p>
            )}
          </section>

          {result.global_plot && (
            <div>
              <h3>Fitted curves by Y column</h3>
              <p className="muted">
                Observed points, fitted curve, confidence band, and prediction band for each Y column.
              </p>
              <PlotlyChart figure={result.global_plot} />
              <AnalysisFigureExportControls
                figure={result.global_plot}
                filenameStem={`${result.table_name}-nonlinear-global-curves`}
              />
            </div>
          )}

          {result.residual_plot && (
            <div>
              <h3>Residual plots</h3>
              <p className="muted">
                Standardized residuals against X, fitted values, observation order, and normal
                theoretical quantiles for each Y column.
              </p>
              <PlotlyChart figure={result.residual_plot} />
              <AnalysisFigureExportControls
                figure={result.residual_plot}
                filenameStem={`${result.table_name}-nonlinear-residuals`}
              />
            </div>
          )}

          {result.global_y_results.map((yr) => (
            <section key={yr.column_index} className="descriptive-column">
              <h3>
                {yr.title} (X: {yr.x_title})
              </h3>
              <dl className="stat-grid">
                <Stat label="n pairs" value={yr.n_pairs} />
                <Stat label="Missing pairs" value={yr.missing_pairs} />
                <Stat label="Non-numeric pairs" value={yr.non_numeric_pairs} />
                <Stat label="Weighted-out pairs" value={yr.weighted_out_pairs} />
                {yr.domain_out_pairs > 0 && (
                  <Stat label="Excluded X pairs" value={yr.domain_out_pairs} />
                )}
                <Stat label="R squared" value={formatNumber(yr.r_squared)} />
              </dl>
              {result.global_fit?.available && (
                <>
                  {yr.parameters.length > 0 ? (
                    <ParameterTable
                      parameters={yr.parameters}
                      confidencePercent={confidencePercent}
                      ciMethod={ciMethod}
                    />
                  ) : (
                    <p className="muted">All parameters are shared or fixed.</p>
                  )}
                  {Object.keys(yr.initial_values).length > 0 && (
                    <p className="muted">
                      Starting values: {formatInitialValues(yr.initial_values)}
                    </p>
                  )}
                </>
              )}
              <InterpolationTable
                points={yr.interpolations}
                confidencePercent={confidencePercent}
              />
              <h4>Residual diagnostics</h4>
              <DiagnosticsBlock
                diag={yr.diagnostics}
                filenameStem={`${result.table_name}-${yr.title}-residuals`}
              />
            </section>
          ))}
        </>
      )}

      {!result.global_fit && result.residual_plot && (
        <div>
          <h3>Residual plots</h3>
          <p className="muted">
            Standardized residuals against X, fitted values, observation order, and normal
            theoretical quantiles for each Y column.
          </p>
          <PlotlyChart figure={result.residual_plot} />
          <AnalysisFigureExportControls
            figure={result.residual_plot}
            filenameStem={`${result.table_name}-nonlinear-residuals`}
          />
        </div>
      )}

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
              <Stat label="Weighted-out pairs" value={yr.weighted_out_pairs} />
              {yr.domain_out_pairs > 0 && (
                <Stat label="Excluded X pairs" value={yr.domain_out_pairs} />
              )}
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
                  Starting values: {formatInitialValues(fit.initial_values)}
                </p>
                <ParameterTable
                  parameters={fit.parameters}
                  confidencePercent={confidencePercent}
                  ciMethod={ciMethod}
                />
                <InterpolationTable
                  points={fit.interpolations}
                  confidencePercent={confidencePercent}
                />
                {fit.rout && <RoutBlock rout={fit.rout} />}
                {fit.note && <p className="muted">{fit.note}</p>}
              </>
            ) : (
              <p className="muted">
                Not available{fit.note ? `: ${fit.note}` : "."}
              </p>
            )}

            <h4>Residual diagnostics</h4>
            <DiagnosticsBlock
              diag={diag}
              filenameStem={`${result.table_name}-${yr.title}-residuals`}
            />
          </section>
        );
      })}
    </div>
  );
}
