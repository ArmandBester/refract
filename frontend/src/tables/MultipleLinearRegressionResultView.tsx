import type { ReactNode } from "react";

import type {
  AssumptionCheck,
  MultipleLinearRegressionResult,
} from "../api/client";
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

export default function MultipleLinearRegressionResultView({
  result,
}: {
  result: MultipleLinearRegressionResult;
}) {
  const params = result.params;
  const confidencePercent = Number((params.confidence_level * 100).toPrecision(12));
  const predictors = result.x_column_titles.join(", ");

  return (
    <div className="descriptive-results">
      <p className="muted">
        Options used: alpha {params.alpha}, confidence level {confidencePercent}%.
        Predictors: {predictors}.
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
            Standardized residuals against leverage, fitted values, observation order, and
            normal theoretical quantiles for each Y column.
          </p>
          <PlotlyChart figure={result.residual_plot} />
        </div>
      )}

      {result.y_results.map((yr) => {
        const reg = yr.regression;
        const diag = yr.diagnostics;
        return (
          <section key={yr.column_index} className="descriptive-column">
            <h3>
              {yr.title} (predictors: {predictors})
            </h3>

            <dl className="stat-grid">
              <Stat label="n rows used" value={yr.n_rows} />
              <Stat label="Missing rows" value={yr.missing_rows} />
              <Stat label="Non-numeric rows" value={yr.non_numeric_rows} />
              <Stat label="Predictor count" value={reg.predictor_count} />
            </dl>
            {(yr.missing_rows > 0 || yr.non_numeric_rows > 0) && (
              <p className="muted">
                Rows with a missing or non-numeric predictor or Y value are
                excluded listwise for this Y column.
              </p>
            )}

            <h4>Fit</h4>
            {reg.available ? (
              <>
                <dl className="stat-grid">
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

                <div className="table-scroll">
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>Term</th>
                        <th>Estimate</th>
                        <th>SE</th>
                        <th>t</th>
                        <th>p-value</th>
                        <th>{confidencePercent}% CI</th>
                        <th>VIF</th>
                      </tr>
                    </thead>
                    <tbody>
                      {reg.coefficients.map((coefficient) => (
                        <tr key={coefficient.term}>
                          <td>{coefficient.term}</td>
                          <td>{formatNumber(coefficient.estimate)}</td>
                          <td>{formatNumber(coefficient.standard_error)}</td>
                          <td>{formatNumber(coefficient.t)}</td>
                          <td>{formatP(coefficient.p_value)}</td>
                          <td>
                            {formatInterval(
                              coefficient.ci_lower,
                              coefficient.ci_upper,
                            )}
                          </td>
                          <td>{formatNumber(coefficient.vif)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                {reg.vif_threshold !== null && (
                  <p className="muted">
                    Predictor collinearity is screened by VIF; values above{" "}
                    {reg.vif_threshold} are flagged in the assumption checks.
                  </p>
                )}
              </>
            ) : (
              <p className="muted">
                Not available{reg.note ? `: ${reg.note}` : "."}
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
              <h4>Residuals and influence</h4>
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
                  </dl>
                  <div className="table-scroll">
                    <table className="data-table">
                      <thead>
                        <tr>
                          <th>Pair</th>
                          <th>Residual</th>
                          <th>Standardized residual</th>
                          <th>Leverage</th>
                          <th>Cook's distance</th>
                          <th>Flag</th>
                        </tr>
                      </thead>
                      <tbody>
                        {yr.residual_points.map((point, index) => (
                          <tr key={index}>
                            <td>{index + 1}</td>
                            <td>{formatNumber(point.residual)}</td>
                            <td>{formatNumber(point.standardized_residual)}</td>
                            <td>{formatNumber(point.leverage)}</td>
                            <td>{formatNumber(point.cooks_distance)}</td>
                            <td>
                              {point.standardized_residual_flagged ||
                              point.cooks_distance_flagged
                                ? "Check"
                                : ""}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                  {yr.influence.note && (
                    <p className="muted">{yr.influence.note}</p>
                  )}
                </>
              ) : (
                <p className="muted">
                  Not available
                  {yr.influence.note ? `: ${yr.influence.note}` : "."}
                </p>
              )}
            </div>
          </section>
        );
      })}
    </div>
  );
}
