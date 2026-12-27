import type { ReactNode } from "react";

import type {
  AssumptionCheck,
  LogisticRegressionResult,
} from "../api/client";
import AnalysisTableExportButton from "./AnalysisTableExportButton";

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

export default function LogisticRegressionResultView({
  result,
}: {
  result: LogisticRegressionResult;
}) {
  const params = result.params;
  const confidencePercent = Number((params.confidence_level * 100).toPrecision(12));
  const predictors = result.predictors
    .map((predictor) =>
      predictor.coding === "categorical"
        ? `${predictor.column} (categorical, reference ${predictor.reference_level})`
        : `${predictor.column} (numeric)`,
    )
    .join(", ");

  return (
    <div className="descriptive-results">
      <p className="muted">
        Options used: alpha {params.alpha}, confidence level {confidencePercent}%.
        Outcome: {result.outcome ? `${result.outcome.column} (reference ${result.outcome.reference_level}, event ${result.outcome.event_level})` : "—"}.
        Predictors: {predictors || "—"}.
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

      <h3>Fit</h3>
      {result.available ? (
        <>
          <dl className="stat-grid">
            <Stat label="Rows used" value={result.n_rows_used} />
            <Stat label="Rows excluded" value={result.n_rows_excluded} />
            <Stat label="Events" value={result.n_events} />
            <Stat label="Non-events" value={result.n_non_events} />
            <Stat
              label="Residual df"
              value={formatNumber(result.residual_degrees_of_freedom)}
            />
            <Stat label="Log-likelihood" value={formatNumber(result.log_likelihood)} />
            <Stat
              label="Null log-likelihood"
              value={formatNumber(result.null_log_likelihood)}
            />
            <Stat label="Null deviance" value={formatNumber(result.null_deviance)} />
            <Stat
              label="Residual deviance"
              value={formatNumber(result.residual_deviance)}
            />
            <Stat label="AIC" value={formatNumber(result.aic)} />
            <Stat label="McFadden R squared" value={formatNumber(result.mcfadden_r2)} />
          </dl>
          <dl className="stat-grid">
            <Stat
              label="Likelihood ratio chi-square"
              value={formatNumber(result.overall.statistic)}
            />
            <Stat label="Likelihood ratio df" value={formatNumber(result.overall.df)} />
            <Stat
              label="Likelihood ratio p-value"
              value={formatP(result.overall.p_value)}
            />
          </dl>

          <h4>Coefficients</h4>
          <div className="table-scroll">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Term</th>
                  <th>Log odds</th>
                  <th>SE</th>
                  <th>z</th>
                  <th>p-value</th>
                  <th>{confidencePercent}% CI (log odds)</th>
                  <th>Odds ratio</th>
                  <th>{confidencePercent}% CI (odds ratio)</th>
                </tr>
              </thead>
              <tbody>
                {result.coefficients.map((coefficient) => (
                  <tr key={coefficient.term}>
                    <td>{coefficient.term}</td>
                    <td>{formatNumber(coefficient.estimate)}</td>
                    <td>{formatNumber(coefficient.standard_error)}</td>
                    <td>{formatNumber(coefficient.z)}</td>
                    <td>{formatP(coefficient.p_value)}</td>
                    <td>
                      {formatInterval(coefficient.ci_lower, coefficient.ci_upper)}
                    </td>
                    <td>{formatNumber(coefficient.odds_ratio)}</td>
                    <td>
                      {formatInterval(
                        coefficient.or_ci_lower,
                        coefficient.or_ci_upper,
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <AnalysisTableExportButton
            filenameStem={`${result.table_name}-logistic-regression`}
            columns={[
              "Term",
              "Log odds",
              "SE",
              "z",
              "p-value",
              `CI lower (${confidencePercent}%)`,
              `CI upper (${confidencePercent}%)`,
              "Odds ratio",
              "OR CI lower",
              "OR CI upper",
            ]}
            rows={result.coefficients.map((coefficient) => [
              coefficient.term,
              coefficient.estimate,
              coefficient.standard_error,
              coefficient.z,
              coefficient.p_value,
              coefficient.ci_lower,
              coefficient.ci_upper,
              coefficient.odds_ratio,
              coefficient.or_ci_lower,
              coefficient.or_ci_upper,
            ])}
          />
          {result.n_rows_excluded > 0 && (
            <p className="muted">
              Rows with a missing outcome or predictor value are excluded listwise.
            </p>
          )}
        </>
      ) : (
        <p className="muted">
          Not available{result.note ? `: ${result.note}` : "."}
        </p>
      )}
    </div>
  );
}
