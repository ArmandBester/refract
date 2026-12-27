import type { BlandAltmanResult } from "../api/client";
import {
  checkStatusLabel,
  formatNumber,
  formatP,
} from "./nonlinearComparisonFormat";

function formatInterval(lower: number | null, upper: number | null): string {
  if (lower === null || upper === null) return "—";
  return `${formatNumber(lower)} to ${formatNumber(upper)}`;
}

export default function BlandAltmanResultView({
  result,
}: {
  result: BlandAltmanResult;
}) {
  const params = result.params;
  const confidencePercent = Number((params.confidence_level * 100).toPrecision(6));

  return (
    <div className="descriptive-results">
      <p className="muted">
        Options used: confidence level {confidencePercent}%, alpha {params.alpha}.
        X = {result.x_column_title}, Y = {result.y_column_title}. Difference = Y - X.
      </p>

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
        <h3>Plain-language summary</h3>
        <div className="plain-summary">
          <p>{result.summary}</p>
        </div>
      </div>

      <section className="descriptive-column">
        <h3>
          {result.y_column_title} vs {result.x_column_title}
        </h3>

        <dl className="stat-grid">
          <div>
            <dt>Complete pairs</dt>
            <dd>{result.n_pairs}</dd>
          </div>
          <div>
            <dt>Missing pairs</dt>
            <dd>{result.missing_pairs}</dd>
          </div>
          <div>
            <dt>Non-numeric pairs</dt>
            <dd>{result.non_numeric_pairs}</dd>
          </div>
        </dl>

        {result.available ? (
          <dl className="stat-grid">
            <div>
              <dt>Bias (mean difference)</dt>
              <dd>{formatNumber(result.bias)}</dd>
            </div>
            <div>
              <dt>SD of differences</dt>
              <dd>{formatNumber(result.sd_differences)}</dd>
            </div>
            <div>
              <dt>Bias standard error</dt>
              <dd>{formatNumber(result.bias_standard_error)}</dd>
            </div>
            <div>
              <dt>{confidencePercent}% CI for bias</dt>
              <dd>{formatInterval(result.bias_ci_lower, result.bias_ci_upper)}</dd>
            </div>
            <div>
              <dt>t (bias = 0)</dt>
              <dd>{formatNumber(result.bias_t)}</dd>
            </div>
            <div>
              <dt>df</dt>
              <dd>{formatNumber(result.bias_df)}</dd>
            </div>
            <div>
              <dt>P value (bias = 0)</dt>
              <dd>{formatP(result.bias_p_value)}</dd>
            </div>
            <div>
              <dt>Lower {confidencePercent}% limit of agreement</dt>
              <dd>{formatNumber(result.lower_loa)}</dd>
            </div>
            <div>
              <dt>Upper {confidencePercent}% limit of agreement</dt>
              <dd>{formatNumber(result.upper_loa)}</dd>
            </div>
            <div>
              <dt>Lower limit CI</dt>
              <dd>
                {formatInterval(
                  result.lower_loa_ci_lower,
                  result.lower_loa_ci_upper,
                )}
              </dd>
            </div>
            <div>
              <dt>Upper limit CI</dt>
              <dd>
                {formatInterval(
                  result.upper_loa_ci_lower,
                  result.upper_loa_ci_upper,
                )}
              </dd>
            </div>
          </dl>
        ) : (
          <p className="muted">
            Bland-Altman analysis is not available for these pairs.
          </p>
        )}

        {result.available && (
          <>
            <h4>Proportional bias</h4>
            {result.proportional_available ? (
              <dl className="stat-grid">
                <div>
                  <dt>Slope (differences on means)</dt>
                  <dd>{formatNumber(result.proportional_slope)}</dd>
                </div>
                <div>
                  <dt>Intercept</dt>
                  <dd>{formatNumber(result.proportional_intercept)}</dd>
                </div>
                <div>
                  <dt>Slope standard error</dt>
                  <dd>{formatNumber(result.proportional_slope_standard_error)}</dd>
                </div>
                <div>
                  <dt>{confidencePercent}% CI for slope</dt>
                  <dd>
                    {formatInterval(
                      result.proportional_slope_ci_lower,
                      result.proportional_slope_ci_upper,
                    )}
                  </dd>
                </div>
                <div>
                  <dt>t (slope = 0)</dt>
                  <dd>{formatNumber(result.proportional_t)}</dd>
                </div>
                <div>
                  <dt>df</dt>
                  <dd>{formatNumber(result.proportional_df)}</dd>
                </div>
                <div>
                  <dt>P value (slope = 0)</dt>
                  <dd>{formatP(result.proportional_p_value)}</dd>
                </div>
              </dl>
            ) : (
              <p className="muted">
                Proportional bias test is not available for these pairs.
              </p>
            )}
          </>
        )}

        {result.notes.length > 0 && (
          <ul className="descriptive-notes">
            {result.notes.map((note, index) => (
              <li key={index}>{note}</li>
            ))}
          </ul>
        )}
      </section>

      {result.available && result.points.length > 0 && (
        <div>
          <h3>Pairs</h3>
          <div className="table-scroll">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Row</th>
                  <th>Mean (X + Y) / 2</th>
                  <th>Difference (Y - X)</th>
                </tr>
              </thead>
              <tbody>
                {result.points.map((point) => (
                  <tr key={point.row_index}>
                    <td>{point.row_index + 1}</td>
                    <td>{formatNumber(point.mean)}</td>
                    <td>{formatNumber(point.difference)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
