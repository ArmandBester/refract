import type { ReactNode } from "react";

import type {
  AssumptionCheck,
  SimpleLinearRegressionResult,
} from "../api/client";
import AnalysisFigureExportControls from "./AnalysisFigureExportControls";
import AnalysisTableExportButton from "./AnalysisTableExportButton";
import PlotlyChart from "./PlotlyChart";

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

export default function SimpleLinearRegressionResultView({
  result,
}: {
  result: SimpleLinearRegressionResult;
}) {
  const params = result.params;
  const confidencePercent = Number((params.confidence_level * 100).toPrecision(12));

  return (
    <div className="descriptive-results">
      <p className="muted">
        Options used: alpha {params.alpha}, confidence level {confidencePercent}%.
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
            filenameStem={`${result.table_name}-simple-linear-residuals`}
          />
        </div>
      )}

      {result.y_results.map((yr) => {
        const corr = yr.correlation;
        const reg = yr.regression;
        const diag = yr.diagnostics;
        const influenceRows = yr.influence.points.map((point, index) => [
          index + 1,
          point.standardized_residual,
          point.leverage,
          point.cooks_distance,
          point.standardized_residual_flagged ||
          point.cooks_distance_flagged ||
          point.leverage_flagged
            ? "Check"
            : "",
        ]);
        return (
          <section key={yr.column_index} className="descriptive-column">
            <h3>
              {yr.title} (X: {yr.x_title})
            </h3>

            <dl className="stat-grid">
              <Stat label="n pairs" value={yr.n_pairs} />
              <Stat label="Missing pairs" value={yr.missing_pairs} />
              <Stat label="Non-numeric pairs" value={yr.non_numeric_pairs} />
            </dl>

            <h4>Correlation</h4>
            {corr.note && <p className="muted">{corr.note}</p>}
            <dl className="stat-grid">
              <Stat label="Pearson r" value={formatNumber(corr.pearson_r)} />
              <Stat label="Pearson p-value" value={formatP(corr.pearson_p_value)} />
              <Stat
                label={`${confidencePercent}% CI for r`}
                value={formatInterval(corr.pearson_ci_lower, corr.pearson_ci_upper)}
              />
              <Stat label="Spearman rho" value={formatNumber(corr.spearman_rho)} />
              <Stat
                label="Spearman p-value"
                value={formatP(corr.spearman_p_value)}
              />
            </dl>

            <h4>Fit</h4>
            {reg.available ? (
              <dl className="stat-grid">
                <Stat label="Slope" value={formatNumber(reg.slope)} />
                <Stat
                  label="Slope SE"
                  value={formatNumber(reg.slope_standard_error)}
                />
                <Stat label="Slope t" value={formatNumber(reg.slope_t)} />
                <Stat label="Slope p-value" value={formatP(reg.slope_p_value)} />
                <Stat
                  label={`Slope ${confidencePercent}% CI`}
                  value={formatInterval(reg.slope_ci_lower, reg.slope_ci_upper)}
                />
                <Stat label="Intercept" value={formatNumber(reg.intercept)} />
                <Stat
                  label="Intercept SE"
                  value={formatNumber(reg.intercept_standard_error)}
                />
                <Stat label="Intercept t" value={formatNumber(reg.intercept_t)} />
                <Stat
                  label="Intercept p-value"
                  value={formatP(reg.intercept_p_value)}
                />
                <Stat
                  label={`Intercept ${confidencePercent}% CI`}
                  value={formatInterval(reg.intercept_ci_lower, reg.intercept_ci_upper)}
                />
                <Stat label="R squared" value={formatNumber(reg.r_squared)} />
                <Stat
                  label="Adjusted R squared"
                  value={formatNumber(reg.adjusted_r_squared)}
                />
                <Stat
                  label="Residual SE"
                  value={formatNumber(reg.residual_standard_error)}
                />
                <Stat
                  label="Residual df"
                  value={formatNumber(reg.residual_degrees_of_freedom)}
                />
                <Stat label="F" value={formatNumber(reg.f_statistic)} />
                <Stat label="F p-value" value={formatP(reg.f_p_value)} />
              </dl>
            ) : (
              <p className="muted">
                Not available{reg.note ? `: ${reg.note}` : "."}
              </p>
            )}

            <h4>Lack of fit</h4>
            {yr.lack_of_fit.available ? (
              <dl className="stat-grid">
                <Stat
                  label="Distinct X values"
                  value={formatNumber(yr.lack_of_fit.distinct_x)}
                />
                <Stat
                  label="Pure error SS"
                  value={formatNumber(yr.lack_of_fit.pure_error_ss)}
                />
                <Stat
                  label="Pure error df"
                  value={formatNumber(yr.lack_of_fit.pure_error_df)}
                />
                <Stat
                  label="Pure error mean square"
                  value={formatNumber(yr.lack_of_fit.pure_error_mean_square)}
                />
                <Stat
                  label="Lack of fit SS"
                  value={formatNumber(yr.lack_of_fit.lack_of_fit_ss)}
                />
                <Stat
                  label="Lack of fit df"
                  value={formatNumber(yr.lack_of_fit.lack_of_fit_df)}
                />
                <Stat
                  label="Lack of fit mean square"
                  value={formatNumber(yr.lack_of_fit.lack_of_fit_mean_square)}
                />
                <Stat
                  label="Lack-of-fit F"
                  value={formatNumber(yr.lack_of_fit.f_statistic)}
                />
                <Stat
                  label="Lack-of-fit p-value"
                  value={formatP(yr.lack_of_fit.p_value)}
                />
              </dl>
            ) : (
              <p className="muted">
                Not available{yr.lack_of_fit.note ? `: ${yr.lack_of_fit.note}` : "."}
              </p>
            )}

            {yr.prediction && (
              <>
                <h4>Prediction at X = {formatNumber(yr.prediction.x)}</h4>
                {yr.prediction.available ? (
                  <dl className="stat-grid">
                    <Stat
                      label="Predicted Y"
                      value={formatNumber(yr.prediction.fitted)}
                    />
                    <Stat
                      label={`${confidencePercent}% CI for mean Y`}
                      value={formatInterval(
                        yr.prediction.confidence_lower,
                        yr.prediction.confidence_upper,
                      )}
                    />
                    <Stat
                      label={`${confidencePercent}% prediction interval for Y`}
                      value={formatInterval(
                        yr.prediction.prediction_lower,
                        yr.prediction.prediction_upper,
                      )}
                    />
                  </dl>
                ) : (
                  <p className="muted">
                    Not available{yr.prediction.note ? `: ${yr.prediction.note}` : "."}
                  </p>
                )}
              </>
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

            <h4>Outlier and influence diagnostics</h4>
            {yr.influence.available ? (
              <>
                <dl className="stat-grid">
                  <Stat
                    label="Standardized residual threshold"
                    value={formatNumber(
                      yr.influence.standardized_residual_threshold,
                    )}
                  />
                  <Stat
                    label="Cook's distance threshold"
                    value={formatNumber(
                      yr.influence.cooks_distance_threshold,
                    )}
                  />
                  <Stat
                    label="Leverage threshold"
                    value={formatNumber(yr.influence.leverage_threshold)}
                  />
                </dl>
                <div className="table-scroll">
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>Pair</th>
                        <th>Standardized residual</th>
                        <th>Leverage</th>
                        <th>Cook's distance</th>
                        <th>Flag</th>
                      </tr>
                    </thead>
                    <tbody>
                      {yr.influence.points.map((point, index) => (
                        <tr key={index}>
                          <td>{index + 1}</td>
                          <td>{formatNumber(point.standardized_residual)}</td>
                          <td>{formatNumber(point.leverage)}</td>
                          <td>{formatNumber(point.cooks_distance)}</td>
                          <td>
                            {point.standardized_residual_flagged ||
                            point.cooks_distance_flagged ||
                            point.leverage_flagged
                              ? "Check"
                              : ""}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <AnalysisTableExportButton
                  filenameStem={`${result.table_name}-${yr.title}-influence`}
                  columns={[
                    "Pair",
                    "Standardized residual",
                    "Leverage",
                    "Cook's distance",
                    "Flag",
                  ]}
                  rows={influenceRows}
                />
                {yr.influence.note && (
                  <p className="muted">{yr.influence.note}</p>
                )}
              </>
            ) : (
              <p className="muted">
                Not available{yr.influence.note ? `: ${yr.influence.note}` : "."}
              </p>
            )}

            {yr.refit_regression && (
              <div className="bubble-trend-refit-comparison">
                <h4>Refit comparison (flagged points omitted)</h4>
                <p className="muted">
                  Omitted point indices: {yr.refit_omitted_indices.join(", ") || "none"}
                </p>
                <table className="analysis-table">
                  <thead>
                    <tr>
                      <th></th>
                      <th>Original</th>
                      <th>Refit</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr>
                      <th>Slope</th>
                      <td>{formatNumber(reg.slope)}</td>
                      <td>{formatNumber(yr.refit_regression?.slope)}</td>
                    </tr>
                    <tr>
                      <th>Intercept</th>
                      <td>{formatNumber(reg.intercept)}</td>
                      <td>{formatNumber(yr.refit_regression?.intercept)}</td>
                    </tr>
                    <tr>
                      <th>R²</th>
                      <td>{formatNumber(reg.r_squared)}</td>
                      <td>{formatNumber(yr.refit_regression?.r_squared)}</td>
                    </tr>
                    <tr>
                      <th>n</th>
                      <td>{reg.n}</td>
                      <td>{yr.refit_regression?.n}</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            )}

            {yr.notes.length > 0 && (
              <ul className="descriptive-notes">
                {yr.notes.map((note, index) => (
                  <li key={index}>{note}</li>
                ))}
              </ul>
            )}
          </section>
        );
      })}
    </div>
  );
}
